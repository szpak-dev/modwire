from enum import StrEnum

from pydantic import BaseModel, Field


class ProjectEntry(BaseModel):
    id: str
    owner: str
    repo: str
    revision: str
    source_root: str


class ScanSettings(BaseModel):
    excluded_patterns: tuple[str, ...]


class BenchmarkConfig(BaseModel):
    scan: ScanSettings
    projects: dict[str, tuple[ProjectEntry, ...]]


class ScanMetrics(BaseModel):
    scan_seconds: float
    cpu_user_seconds: float
    cpu_system_seconds: float
    files_found: int
    files_built: int
    files_excluded: int
    directories_pruned: int
    selected_sources_sha256: str
    workers: int
    runtime_version: str
    native_resource_digest: str
    python_version: str
    dependencies: dict[str, str]


class Outcome(StrEnum):
    PASSED = "passed"
    TIMEOUT = "timeout"
    FAILED = "failed"
    INTERRUPTED = "interrupted"
    MONITOR_FAILED = "monitor_failed"
    DIRTY_CLEANUP = "dirty_cleanup"


class ResourceSample(BaseModel):
    seconds: float
    rss_bytes: int
    processes: int


class ProcessResult(BaseModel):
    outcome: Outcome
    detail: str
    wall_seconds: float
    exit_code: int
    peak_rss_bytes: int
    samples: list[ResourceSample]
    remaining_pids: list[int]


class Measurement(BaseModel):
    project: str
    language: str
    project_revision: str
    arm: str
    repetition: int
    directory: str
    process: ProcessResult
    metrics: list[ScanMetrics] = Field(max_length=1)


class SourceSnapshot(BaseModel):
    root: str
    revision: str
    digest: str
    files: dict[str, str]


class RunManifest(BaseModel):
    schema_version: int = 1
    label: str
    started_at: str
    status: str
    config_digest: str
    harness_digest: str
    baseline: SourceSnapshot
    candidate: SourceSnapshot
    deadline_seconds: float
    deadline_enforced: bool = True
    allow_worker_change: bool = False
    minimum_pairs: int
    selected_projects: tuple[str, ...]
    host: str
    python_version: str
    runtime_path: str


class Comparison(BaseModel):
    project: str
    pairs: int
    baseline_failures: int
    candidate_failures: int
    baseline_median: list[float] = Field(max_length=1)
    candidate_median: list[float] = Field(max_length=1)
    paired_delta: list[float] = Field(max_length=1)
    baseline_noise: list[float] = Field(max_length=1)
    decision: str


class RunSummary(BaseModel):
    comparisons: list[Comparison]
