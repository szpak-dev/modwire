import argparse
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import time
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from .comparison import RunComparison
from .guard import ProcessGuard
from .history import RunHistory
from .models import BenchmarkConfig, Measurement, Outcome, RunManifest, RunSummary, ScanMetrics, SourceSnapshot
from .ordinary import OrdinaryFailure, OrdinaryManifest, ProjectTimings


class ScanAttempt(BaseModel):
    command: list[str]
    started_at: str
    status: str
    elapsed_seconds: list[float]
    detail: str


class Arguments(argparse.Namespace):
    command: str
    repository: Path
    config: Path
    clone_root: Path
    history: Path
    baseline_ref: str
    baseline_run: list[Path]
    candidate_snapshot: list[Path]
    label: str
    repeat: int
    only: list[str]
    deadline: float
    no_deadline: bool
    allow_worker_change: bool
    last: int


class BenchmarkCommand:
    def parse(self) -> Arguments:
        parser = argparse.ArgumentParser(description="Record and compare fresh-process big-project scan metrics.")
        parser.add_argument("command", choices=("run", "history"))
        parser.add_argument("--repository", type=Path, default=Path.cwd())
        parser.add_argument("--config", type=Path, default=Path("tests/extraction/big_projects/projects.json"))
        parser.add_argument("--clone-root", type=Path, default=Path.home() / ".cache/modwire/big_projects")
        parser.add_argument("--history", type=Path, default=Path(".dev/benchmarks/big-projects"))
        baseline = parser.add_mutually_exclusive_group()
        baseline.add_argument("--baseline-ref", default="HEAD")
        baseline.add_argument(
            "--baseline-run",
            type=Path,
            nargs=1,
            default=[],
            help="Use a previous recorded candidate as the control for the next fix.",
        )
        parser.add_argument("--label", default="working-tree")
        parser.add_argument(
            "--candidate-snapshot",
            type=Path,
            nargs=1,
            default=[],
            help="Use a saved source snapshot manifest as the immutable candidate.",
        )
        parser.add_argument("--repeat", type=int, default=3)
        parser.add_argument("--only", action="append", default=[])
        parser.add_argument(
            "--last", type=int, default=5, help="Show the latest N history runs; 0 shows all retained runs."
        )
        parser.add_argument("--deadline", type=float, default=15.0)
        parser.add_argument("--no-deadline", action="store_true", help="Let scans finish without a time limit.")
        parser.add_argument(
            "--allow-worker-change",
            action="store_true",
            help="Compare an intentional language-wide worker policy change while retaining source-selection checks.",
        )
        args = parser.parse_args(namespace=Arguments())
        if args.repeat < 3 or not 0 < args.deadline <= 15:
            parser.error("Use at least three pairs and a deadline greater than zero and at most 15 seconds.")
        if args.last < 0:
            parser.error("--last must be zero or greater")
        return args

    def execute(self) -> int:
        args = self.parse()
        history = RunHistory(args.history.resolve())
        if args.command == "history":
            self.display_history(args, history)
            return 0
        return self.run(args, history)

    def display_history(self, args: Arguments, history: RunHistory) -> None:
        paths = sorted(
            (*history.root.glob("*/run.json"), *(history.root / "ordinary").glob("*/run.json")),
            key=lambda path: path.parent.name,
        )
        if args.last:
            paths = paths[-args.last :]
        selected = tuple(args.only)
        for path in paths:
            if path.parent.parent == history.root / "ordinary":
                ordinary = OrdinaryManifest.model_validate_json(path.read_bytes())
                print(
                    f"{path.parent.name} {ordinary.status} BPTT {ordinary.source.digest[:12]} "
                    f"{len(ordinary.projects)} projects, {ordinary.repetitions} repetitions"
                )
                timings = path.parent / "timings.json"
                if timings.is_file():
                    self.display_ordinary(ProjectTimings.model_validate_json(timings.read_bytes()), selected)
                for project in ordinary.projects:
                    if selected and project not in selected:
                        continue
                    failure_path = path.parent / project / "failure.json"
                    if failure_path.is_file():
                        failure = OrdinaryFailure.model_validate_json(failure_path.read_bytes())
                        print(f"{failure.project}: failed after {failure.elapsed_seconds:.3f}s: {failure.detail}")
            else:
                run = RunManifest.model_validate_json(path.read_bytes())
                print(f"{path.parent.name} {run.status} paired {run.label} {run.candidate.digest[:12]}")
                summary = path.parent / "summary.json"
                if summary.is_file():
                    comparisons = RunSummary.model_validate_json(summary.read_bytes())
                    self.display(
                        RunSummary(
                            comparisons=[
                                row for row in comparisons.comparisons if not selected or row.project in selected
                            ]
                        )
                    )

    def run(self, args: Arguments, history: RunHistory) -> int:
        repo = args.repository.resolve()
        config_path = args.config.resolve()
        config = BenchmarkConfig.model_validate_json(config_path.read_bytes())
        selected = [
            (lang, p)
            for lang, projects in config.projects.items()
            for p in projects
            if not args.only or f"{lang}/{p.id}" in args.only
        ]
        missing = set(args.only) - {f"{lang}/{p.id}" for lang, p in selected}
        if missing:
            raise ValueError(f"Unknown projects: {sorted(missing)}")
        directory = history.create()
        print(f"Run history {directory}", flush=True)
        candidate = (
            SourceSnapshot.model_validate_json(args.candidate_snapshot[0].read_bytes())
            if args.candidate_snapshot
            else history.snapshot(repo)
        )
        baseline = self.baseline(args, repo, directory)
        candidate_root = directory / "candidate"
        for name in candidate.files:
            target = candidate_root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(Path(candidate.root) / name, target)
            if hashlib.sha256(target.read_bytes()).hexdigest() != candidate.files[name]:
                raise ValueError(f"Source changed during capture: {name}")
        candidate = candidate.model_copy(update={"root": str(candidate_root)})
        frozen_config = directory / "projects.json"
        shutil.copy2(config_path, frozen_config)
        harness = hashlib.sha256()
        for source in sorted(Path(__file__).parent.glob("*.py")):
            harness.update(source.name.encode() + b"\0" + source.read_bytes() + b"\0")
            target = directory / "harness/scripts/benchmarks/big_projects" / source.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        manifest = RunManifest(
            label=args.label,
            started_at=datetime.now(UTC).isoformat(),
            status="running",
            config_digest=hashlib.sha256(frozen_config.read_bytes()).hexdigest(),
            harness_digest=harness.hexdigest(),
            baseline=baseline,
            candidate=candidate,
            deadline_seconds=args.deadline,
            deadline_enforced=not args.no_deadline,
            allow_worker_change=args.allow_worker_change,
            minimum_pairs=args.repeat,
            selected_projects=tuple(f"{lang}/{p.id}" for lang, p in selected),
            host=platform.platform(),
            python_version=sys.version,
            runtime_path=os.environ["PATH"],
        )
        history.write(directory / "run.json", manifest)
        summary = RunSummary(comparisons=[])
        comparison = RunComparison(allow_worker_change=args.allow_worker_change)
        try:
            for arm in (baseline, candidate):
                env = self.environment(repo, directory, arm)
                subprocess.run(
                    [sys.executable, "-m", "compileall", "-q", str(Path(arm.root) / "src")], env=env, check=True
                )
                subprocess.run(
                    [
                        sys.executable,
                        "-c",
                        "from modwire.application import ModwireApplication; ModwireApplication.create()",
                    ],
                    env=env,
                    check=True,
                )
            for language, project in selected:
                clone = args.clone_root.resolve() / language / project.id
                revision = subprocess.check_output(["git", "-C", str(clone), "rev-parse", "HEAD"], text=True).strip()
                if revision != project.revision:
                    raise ValueError(f"{project.id} expected {project.revision}, got {revision}")
                source_root = clone / project.source_root
                if not source_root.is_dir():
                    raise ValueError(f"Missing source root {source_root}")
                rows: list[Measurement] = []
                repetition = 0
                target = args.repeat
                while repetition < target:
                    repetition += 1
                    arms = [("baseline", baseline), ("candidate", candidate)]
                    if repetition % 2 == 0:
                        arms.reverse()
                    for arm_name, arm in arms:
                        folder = directory / "scans" / language / project.id / str(repetition) / arm_name
                        folder.mkdir(parents=True, exist_ok=False)
                        command = [
                            sys.executable,
                            "-m",
                            "scripts.benchmarks.big_projects.worker",
                            str(folder / "metrics.json"),
                            language,
                            str(source_root),
                            str(frozen_config),
                        ]
                        env = self.environment(repo, directory, arm)
                        attempt = ScanAttempt(
                            command=command,
                            started_at=datetime.now(UTC).isoformat(),
                            status="running",
                            elapsed_seconds=[],
                            detail="",
                        )
                        history.write(folder / "attempt.json", attempt)
                        started = time.perf_counter()
                        try:
                            process = ProcessGuard(args.deadline, enforce_deadline=not args.no_deadline).run(
                                command, env, folder
                            )
                        except BaseException as error:
                            history.write(
                                folder / "attempt.json",
                                attempt.model_copy(
                                    update={
                                        "status": "interrupted",
                                        "elapsed_seconds": [time.perf_counter() - started],
                                        "detail": str(error),
                                    }
                                ),
                            )
                            raise
                        history.write(
                            folder / "attempt.json",
                            attempt.model_copy(
                                update={
                                    "status": process.outcome.value,
                                    "elapsed_seconds": [process.wall_seconds],
                                    "detail": process.detail,
                                }
                            ),
                        )
                        metrics_path = folder / "metrics.json"
                        metrics = (
                            [ScanMetrics.model_validate_json(metrics_path.read_bytes())]
                            if metrics_path.is_file()
                            else []
                        )
                        if process.outcome is Outcome.PASSED and (
                            not metrics or (not args.no_deadline and metrics[0].scan_seconds > args.deadline)
                        ):
                            process = process.model_copy(
                                update={"outcome": Outcome.FAILED, "detail": "Missing or late scan metrics"}
                            )
                        result = Measurement(
                            project=project.id,
                            language=language,
                            project_revision=revision,
                            arm=arm_name,
                            repetition=repetition,
                            directory=str(folder),
                            process=process,
                            metrics=metrics,
                        )
                        history.write(folder / "result.json", result)
                        rows.append(result)
                        print(
                            f"{language}/{project.id} pair {repetition} {arm_name} "
                            f"{process.outcome.value} {process.wall_seconds:.3f}s",
                            flush=True,
                        )
                        if process.outcome is Outcome.INTERRUPTED:
                            raise KeyboardInterrupt
                    target = max(target, comparison.target_pairs(rows, args.repeat))
                summary.comparisons.append(comparison.summarize(f"{language}/{project.id}", rows))
                history.write(directory / "summary.json", summary)
                self.display(RunSummary(comparisons=summary.comparisons[-1:]))
        except BaseException:
            history.write(directory / "run.json", manifest.model_copy(update={"status": "interrupted"}))
            raise
        history.write(directory / "run.json", manifest.model_copy(update={"status": "complete"}))
        self.display(summary)
        return int(any(r.decision not in ("faster", "within noise") for r in summary.comparisons))

    def baseline(self, args: Arguments, repo: Path, directory: Path) -> SourceSnapshot:
        if args.baseline_run:
            previous = RunManifest.model_validate_json((args.baseline_run[0] / "run.json").read_bytes()).candidate
            root = directory / "baseline"
            for name, digest in previous.files.items():
                source = Path(previous.root) / name
                if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
                    raise ValueError(f"Previous snapshot changed: {source}")
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
            return previous.model_copy(update={"root": str(root)})
        control_ref = subprocess.check_output(
            ["git", "-C", str(repo), "rev-parse", args.baseline_ref], text=True
        ).strip()
        baseline_root = directory / "baseline"
        baseline_root.mkdir()
        archive = directory / "baseline.tar"
        with archive.open("xb") as stream:
            subprocess.run(["git", "-C", str(repo), "archive", control_ref, "src"], stdout=stream, check=True)
        with tarfile.open(archive) as stream:
            stream.extractall(baseline_root, filter="data")
        baseline_files = {
            p.relative_to(baseline_root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((baseline_root / "src").rglob("*"))
            if p.is_file()
        }
        digest = hashlib.sha256()
        for name, value in baseline_files.items():
            digest.update(name.encode() + b"\0" + value.encode() + b"\0")
        return SourceSnapshot(
            root=str(baseline_root), revision=control_ref, digest=digest.hexdigest(), files=baseline_files
        )

    def environment(self, repo: Path, directory: Path, source: SourceSnapshot) -> dict[str, str]:
        return {
            "PATH": os.environ["PATH"],
            "HOME": os.environ["HOME"],
            "PYTHONPATH": os.pathsep.join((str(Path(source.root) / "src"), str(directory / "harness"))),
            "PYTHONPYCACHEPREFIX": str(directory / "bytecode"),
        }

    def display_ordinary(self, timings: ProjectTimings, selected: tuple[str, ...] = ()) -> None:
        rows = [row for row in timings.projects if not selected or row.project in selected]
        scans = sum(len(row.timings_seconds) for row in rows)
        within_deadline = sum(not row.failed and max(row.timings_seconds) < 15 for row in rows)
        higher = sum(bool(row.previous) and row.previous[0].delta_seconds > 0 for row in rows)
        unpaired = sum(not row.previous for row in rows)
        print(
            f"BPTT: {len(rows)} timed projects, {scans} scans; "
            f"{within_deadline}/{len(rows)} below 15s in every scan; "
            f"{higher} higher medians; {unpaired} without a compatible previous run"
        )
        for row in rows:
            change = "no compatible previous run"
            if row.previous:
                previous = row.previous[0]
                change = (
                    f"change {previous.delta_seconds:+.3f}s ({previous.delta_percent:+.1f}%) "
                    f"against {Path(previous.run).name}"
                )
            print(
                f"{row.project}: median {row.median_seconds:.3f}s, "
                f"range {min(row.timings_seconds):.3f}-{max(row.timings_seconds):.3f}s, "
                f"{len(row.timings_seconds)} samples, {change}"
            )

    def display(self, summary: RunSummary) -> None:
        for row in summary.comparisons:
            baseline = f"{row.baseline_median[0]:.3f}s" if row.baseline_median else "timeout/failure"
            candidate = f"{row.candidate_median[0]:.3f}s" if row.candidate_median else "timeout/failure"
            delta = f"{row.paired_delta[0]:+.3f}s" if row.paired_delta else "unmeasured"
            print(
                f"{row.project}: {baseline} -> {candidate}, paired {delta}, {row.decision}, "
                f"failures {row.baseline_failures}/{row.candidate_failures}, {row.pairs} pairs",
                flush=True,
            )
