import hashlib
import importlib.metadata
import platform
import sys
from datetime import UTC, datetime
from pathlib import Path
from statistics import median

from pydantic import BaseModel

from .history import RunHistory
from .models import SourceSnapshot


class OrdinaryManifest(BaseModel):
    schema_version: int = 1
    mode: str = "repeated scans in one host"
    started_at: str
    status: str
    source: SourceSnapshot
    config_digest: str
    python_version: str
    host: str
    repetitions: int
    projects: tuple[str, ...]
    profiled: bool
    dependencies: dict[str, str]
    elapsed_seconds: float = 0.0


class OrdinarySample(BaseModel):
    project: str
    project_revision: str
    repetition: int
    scan_seconds: float
    cpu_seconds: float
    files_found: int
    files_built: int
    files_excluded: int
    directories_pruned: int
    selected_sources_sha256: str
    workers: int
    runtime_version: str
    native_resource_digest: str


class OrdinaryHistory:
    def __init__(self, repository: Path, config_document: str, repetitions: int, projects: tuple[str, ...]) -> None:
        self.history = RunHistory(repository / ".dev/benchmarks/big-projects/ordinary")
        self.directory = self.history.create()
        (self.directory / "projects.json").write_text(config_document, encoding="utf-8")
        self.manifest = OrdinaryManifest(
            started_at=datetime.now(UTC).isoformat(),
            status="running",
            source=self.history.snapshot(repository),
            config_digest=hashlib.sha256(config_document.encode()).hexdigest(),
            python_version=sys.version,
            host=platform.platform(),
            repetitions=repetitions,
            projects=projects,
            profiled=sys.monitoring.get_tool(sys.monitoring.PROFILER_ID) is not None,
            dependencies={name: importlib.metadata.version(name) for name in ("pydantic", "pydantic-core", "wireup")},
        )
        self.history.write(self.directory / "run.json", self.manifest)
        print(f"BPTT run history: {self.directory}", flush=True)

    def save(self, sample: OrdinarySample) -> None:
        folder = self.directory / sample.project
        folder.mkdir(parents=True, exist_ok=True)
        self.history.write(folder / f"{sample.repetition}.json", sample)

    def finish(self, status: str) -> None:
        elapsed = (datetime.now(UTC) - datetime.fromisoformat(self.manifest.started_at)).total_seconds()
        self.history.write(
            self.directory / "run.json", self.manifest.model_copy(update={"status": status, "elapsed_seconds": elapsed})
        )
        self.summarize()

    def failure(self, project: str, detail: str, elapsed_seconds: float) -> None:
        folder = self.directory / project
        folder.mkdir(parents=True, exist_ok=True)
        self.history.write(
            folder / "failure.json",
            OrdinaryFailure(project=project, detail=detail, elapsed_seconds=elapsed_seconds),
        )

    def summarize(self) -> None:
        comparisons: list[ProjectTiming] = []
        failures: list[OrdinaryFailure] = []
        for project in self.manifest.projects:
            failure = self.directory / project / "failure.json"
            if failure.is_file():
                failures.append(OrdinaryFailure.model_validate_json(failure.read_bytes()))
            samples = self.samples(self.directory, project)
            if not samples:
                continue
            times = [sample.scan_seconds for sample in samples]
            previous: list[PreviousTiming] = []
            for path in sorted(self.history.root.glob("*/run.json"), reverse=True):
                if path.parent == self.directory:
                    continue
                run = OrdinaryManifest.model_validate_json(path.read_bytes())
                if (
                    run.started_at >= self.manifest.started_at
                    or run.status != "complete"
                    or run.config_digest != self.manifest.config_digest
                    or run.python_version != self.manifest.python_version
                    or run.host != self.manifest.host
                    or run.profiled != self.manifest.profiled
                    or run.dependencies != self.manifest.dependencies
                ):
                    continue
                old = self.samples(path.parent, project)
                if not old:
                    continue
                current = samples[0]
                if any(
                    (item.project_revision, item.workers, item.runtime_version, item.selected_sources_sha256)
                    != (
                        current.project_revision,
                        current.workers,
                        current.runtime_version,
                        current.selected_sources_sha256,
                    )
                    for item in old
                ):
                    continue
                before = median(item.scan_seconds for item in old)
                difference = median(times) - before
                previous = [
                    PreviousTiming(
                        run=str(path.parent),
                        median_seconds=before,
                        delta_seconds=difference,
                        delta_percent=100 * difference / before,
                    )
                ]
                break
            comparison = ProjectTiming(
                project=project,
                timings_seconds=times,
                median_seconds=median(times),
                previous=previous,
                failed=(self.directory / project / "failure.json").is_file(),
            )
            comparisons.append(comparison)
            if previous:
                print(
                    f"  {project} median={comparison.median_seconds:.3f}s "
                    f"change={previous[0].delta_seconds:+.3f}s ({previous[0].delta_percent:+.1f}%) "
                    f"against {Path(previous[0].run).name}"
                )
        self.history.write(self.directory / "timings.json", TimingHistory(projects=comparisons, failures=failures))

    def samples(self, directory: Path, project: str) -> list[OrdinarySample]:
        return [
            OrdinarySample.model_validate_json(path.read_bytes())
            for path in sorted((directory / project).glob("[0-9]*.json"))
        ]


class OrdinaryFailure(BaseModel):
    project: str
    detail: str
    elapsed_seconds: float


class PreviousTiming(BaseModel):
    run: str
    median_seconds: float
    delta_seconds: float
    delta_percent: float


class ProjectTiming(BaseModel):
    project: str
    timings_seconds: list[float]
    median_seconds: float
    previous: list[PreviousTiming]
    failed: bool


class ProjectTimings(BaseModel):
    projects: list[ProjectTiming]


class TimingHistory(ProjectTimings):
    failures: list[OrdinaryFailure]
