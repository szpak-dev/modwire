from __future__ import annotations

import argparse
import hashlib
import json
import resource
import statistics
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

from modwire.application import ModwireApplication, ScanPolicy
from scripts.benchmarks.big_projects.ordinary import OrdinaryHistory, OrdinarySample

from .argument_default import ArgumentDefault
from .arguments import BenchmarkArguments
from .profiling.benchmark import ProfileBenchmark
from .project import Project


class BigProjectBenchmark:
    repository_root = Path(__file__).resolve().parents[3]
    default_config = Path(__file__).with_name("projects.json")

    def __init__(
        self,
        config: dict[str, Any],
        clone_root: Path,
        refresh: bool,
        repetitions: int,
        profile_max_workers: int | ArgumentDefault,
    ) -> None:
        self.config = config
        self.clone_root = clone_root
        self.refresh = refresh
        self.repetitions = repetitions
        self.profile_max_workers = profile_max_workers
        self.application = ModwireApplication.create()

    @classmethod
    def main(cls) -> int:
        parser = argparse.ArgumentParser(description="Measure Modwire extraction on large public projects.")
        parser.add_argument("--config", type=Path, default=cls.default_config)
        parser.add_argument("--clone-root", type=Path, default=ArgumentDefault.UNSET)
        parser.add_argument("--refresh", action="store_true")
        parser.add_argument("--repeat", type=int, default=3)
        parser.add_argument("--only", metavar="LANGUAGE/PROJECT", action="append", default=[])
        parser.add_argument("--profile-dir", type=Path, default=ArgumentDefault.UNSET)
        parser.add_argument("--profile-max-workers", type=int, default=ArgumentDefault.UNSET)
        arguments = parser.parse_args(namespace=BenchmarkArguments())
        if arguments.repeat < 1:
            parser.error("--repeat must be at least 1")
        if arguments.profile_max_workers is not ArgumentDefault.UNSET and arguments.profile_max_workers < 1:
            parser.error("--profile-max-workers must be at least 1")
        config = cls.load_config(arguments.config)
        configured_root = cls.repository_root / Path(config["github"]["clone_root"]).expanduser()
        clone_root = configured_root if arguments.clone_root is ArgumentDefault.UNSET else arguments.clone_root
        benchmark = cls(config, clone_root, arguments.refresh, arguments.repeat, arguments.profile_max_workers)
        if arguments.profile_dir is not ArgumentDefault.UNSET:
            profile = ProfileBenchmark(arguments.config, benchmark.clone_root, arguments.profile_dir)
            if arguments.profile_max_workers is not ArgumentDefault.UNSET:
                profile = replace(profile, max_workers=min(profile.max_workers, arguments.profile_max_workers))
            return benchmark.run(set(arguments.only), profile.run)
        return benchmark.run(set(arguments.only), benchmark.measure_projects)

    @staticmethod
    def load_config(path: Path) -> dict[str, Any]:
        with path.open(encoding="utf-8") as config_file:
            return cast(dict[str, Any], json.load(config_file))

    def run(self, selected: set[str], measure: Callable[[list[Project]], int]) -> int:
        projects = [project for project in self.projects() if not selected or project.label in selected]
        missing = sorted(selected - {project.label for project in projects})
        if missing:
            print(f"Unknown project label(s): {', '.join(missing)}", file=sys.stderr)
            return 2
        return measure(projects)

    def measure_projects(self, projects: list[Project]) -> int:
        self.clone_root.mkdir(parents=True, exist_ok=True)
        print(f"Big project root: {self.clone_root}")
        print(f"Projects: {len(projects)}")
        self.history = OrdinaryHistory(
            self.repository_root,
            json.dumps(self.config, sort_keys=True),
            self.repetitions,
            tuple(project.label for project in projects),
        )
        try:
            failures = sum(not self.measure(project) for project in projects)
        except BaseException:
            self.history.finish("interrupted")
            raise
        self.history.finish("failed" if failures else "complete")
        return 1 if failures else 0

    def projects(self) -> list[Project]:
        configured = cast(dict[str, list[dict[str, Any]]], self.config["projects"])
        projects: list[Project] = []
        for language, entries in configured.items():
            for entry in entries:
                projects.append(
                    Project(
                        language=language,
                        project_id=self.required_string(entry, "id"),
                        owner=self.required_string(entry, "owner"),
                        repository=self.required_string(entry, "repo"),
                        revision=self.required_string(entry, "revision"),
                        source_root=self.required_string(entry, "source_root"),
                    )
                )
        return projects

    def measure(self, project: Project) -> bool:
        project_root = self.clone_root / project.language / project.project_id
        started = time.perf_counter()
        print(f"\n{project.label} ({project.full_name})")
        try:
            sync_seconds = self.synchronize(project, project_root)
            source_root = project_root / project.source_root
            if not source_root.is_dir():
                raise RuntimeError(f"Configured source root is not a directory: {source_root}")
            self.measure_extraction(project, source_root, sync_seconds, started)
            return True
        except Exception as error:
            self.history.failure(project.label, str(error), time.perf_counter() - started)
            print(f"  failed after {time.perf_counter() - started:.2f}s: {error}", file=sys.stderr)
            return False

    def measure_extraction(self, project: Project, project_root: Path, sync_seconds: float, started: float) -> None:
        if self.profile_max_workers is not ArgumentDefault.UNSET:
            strategy = self.application.extraction.request(project.language, str(project_root)).strategy
            strategy.batch_config = strategy.batch_config.model_copy(
                update={"max_workers": min(self.profile_max_workers, strategy.batch_config.max_workers)}
            )
        generate_map_durations: list[float] = []
        measurements: list[tuple[int, int, int, int]] = []
        reference_code_map = None
        for repetition in range(1, self.repetitions + 1):
            cpu_before = self.cpu_seconds()
            extract_started = time.perf_counter()
            code_map = self.application.generate_map(project.language, str(project_root), self.scan_policy())
            generate_map_durations.append(time.perf_counter() - extract_started)
            cpu_seconds = self.cpu_seconds() - cpu_before
            extraction = code_map.extraction
            selected = [
                (str(item.source_id), item.relative_path, item.content_digest) for item in extraction.manifest.sources
            ]
            self.history.save(
                OrdinarySample(
                    project=project.label,
                    project_revision=project.revision,
                    repetition=repetition,
                    scan_seconds=generate_map_durations[-1],
                    cpu_seconds=cpu_seconds,
                    files_found=extraction.files_found,
                    files_built=len(extraction.files),
                    files_excluded=extraction.files_excluded,
                    directories_pruned=extraction.directories_pruned,
                    selected_sources_sha256=hashlib.sha256(
                        json.dumps(selected, separators=(",", ":")).encode()
                    ).hexdigest(),
                    workers=self.application.extraction.request(
                        project.language, str(project_root)
                    ).strategy.batch_config.max_workers,
                    runtime_version=extraction.manifest.runtime.version,
                    native_resource_digest=extraction.manifest.runtime.resource_digest,
                )
            )
            if reference_code_map is None:
                reference_code_map = code_map
            elif code_map != reference_code_map:
                raise RuntimeError("Public CodeMap changed between repeated extractions")
            measurements.append(
                (
                    extraction.files_found,
                    extraction.files_excluded,
                    extraction.directories_pruned,
                    len(extraction.files),
                )
            )
        if len(set(measurements)) != 1:
            raise RuntimeError(f"Extraction metrics changed between runs: {measurements}")
        files_found, files_excluded, directories_pruned, files_built = measurements[0]
        generate_map_runs = ",".join(f"{duration:.3f}" for duration in generate_map_durations)
        print(
            "  "
            f"sync={sync_seconds:.2f}s "
            f"source_root={project.source_root} "
            f"generate_map_median={statistics.median(generate_map_durations):.3f}s "
            f"generate_map_runs=[{generate_map_runs}] "
            f"total={time.perf_counter() - started:.2f}s "
            f"files_found={files_found} "
            f"files_built={files_built} "
            f"excluded_files={files_excluded} "
            f"pruned_directories={directories_pruned}"
        )

    def cpu_seconds(self) -> float:
        usage = [resource.getrusage(kind) for kind in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]
        return sum(item.ru_utime + item.ru_stime for item in usage)

    def scan_policy(self) -> ScanPolicy:
        configured = cast(dict[str, list[str]], self.config["scan"])
        return ScanPolicy(excluded_patterns=tuple(configured["excluded_patterns"]))

    def synchronize(self, project: Project, project_root: Path) -> float:
        started = time.perf_counter()
        if not project_root.exists():
            project_root.parent.mkdir(parents=True, exist_ok=True)
            self.clone(project, project_root)
        elif not (project_root / ".git").is_dir():
            raise RuntimeError(f"Existing path is not a git clone: {project_root}")
        elif self.refresh:
            self.pin_revision(project, project_root)
        actual_revision = self.read(["git", "rev-parse", "HEAD"], project_root)
        if actual_revision != project.revision:
            raise RuntimeError(
                f"Expected {project.label} revision {project.revision}, found {actual_revision}; use --refresh"
            )
        return time.perf_counter() - started

    def clone(self, project: Project, project_root: Path) -> None:
        clone_config = self.config["github"]["clone"]
        command = ["git", "clone"]
        if clone_config.get("depth"):
            command.extend(["--depth", str(clone_config["depth"])])
        if clone_config.get("single_branch"):
            command.append("--single-branch")
        if clone_config.get("tags") is False:
            command.append("--no-tags")
        command.extend([self.clone_url(project), str(project_root)])
        self.execute(command, self.repository_root)
        if self.read(["git", "rev-parse", "HEAD"], project_root) != project.revision:
            self.pin_revision(project, project_root)

    def pin_revision(self, project: Project, project_root: Path) -> None:
        command = ["git", "fetch", "--prune"]
        clone_config = self.config["github"]["clone"]
        if clone_config.get("depth"):
            command.append(f"--depth={clone_config['depth']}")
        if clone_config.get("tags") is False:
            command.append("--no-tags")
        command.extend(["origin", project.revision])
        self.execute(command, project_root)
        self.execute(["git", "checkout", "--detach", project.revision], project_root)

    def clone_url(self, project: Project) -> str:
        github = self.config["github"]
        return f"{github['scheme']}://{github['host']}/{project.full_name}.git"

    @staticmethod
    def required_string(entry: dict[str, Any], key: str) -> str:
        value = cast(str, entry[key])
        if not value:
            raise ValueError(f"Project entry requires a non-empty {key!r} string.")
        return value

    @staticmethod
    def execute(command: list[str], working_directory: Path) -> None:
        result = subprocess.run(command, cwd=working_directory, text=True, capture_output=True, check=False)
        if result.returncode != 0:
            message = result.stderr.strip() or result.stdout.strip()
            raise RuntimeError(f"{' '.join(command)} failed: {message}")

    @staticmethod
    def read(command: list[str], working_directory: Path) -> str:
        result = subprocess.run(command, cwd=working_directory, text=True, capture_output=True, check=False)
        if result.returncode != 0:
            message = result.stderr.strip() or result.stdout.strip()
            raise RuntimeError(f"{' '.join(command)} failed: {message}")
        return result.stdout.strip()


if __name__ == "__main__":
    raise SystemExit(BigProjectBenchmark.main())
