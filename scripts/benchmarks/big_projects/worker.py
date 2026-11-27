import hashlib
import importlib.metadata
import json
import resource
import sys
import time
from pathlib import Path

from modwire.application import ModwireApplication, ScanPolicy

from .history import RunHistory
from .models import BenchmarkConfig, ScanMetrics


class ScanWorker:
    def run(self, output: Path, language: str, root: str, config: Path) -> None:
        policy = BenchmarkConfig.model_validate_json(config.read_bytes()).scan
        started = time.perf_counter()
        application = ModwireApplication.create()
        request = application.extraction.request(language, root)
        code_map = application.generate_map(language, root, ScanPolicy(excluded_patterns=policy.excluded_patterns))
        elapsed = time.perf_counter() - started
        extraction = code_map.extraction
        selected = [
            (str(item.source_id), item.relative_path, item.content_digest) for item in extraction.manifest.sources
        ]
        usage = [resource.getrusage(kind) for kind in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]
        result = ScanMetrics(
            scan_seconds=elapsed,
            cpu_user_seconds=sum(item.ru_utime for item in usage),
            cpu_system_seconds=sum(item.ru_stime for item in usage),
            files_found=extraction.files_found,
            files_built=len(extraction.files),
            files_excluded=extraction.files_excluded,
            directories_pruned=extraction.directories_pruned,
            selected_sources_sha256=hashlib.sha256(json.dumps(selected, separators=(",", ":")).encode()).hexdigest(),
            workers=request.strategy.batch_config.max_workers,
            runtime_version=extraction.manifest.runtime.version,
            native_resource_digest=extraction.manifest.runtime.resource_digest,
            python_version=sys.version,
            dependencies={name: importlib.metadata.version(name) for name in ("pydantic", "pydantic-core", "wireup")},
        )
        RunHistory(output.parent).write(output, result)


if __name__ == "__main__":
    ScanWorker().run(Path(sys.argv[1]), sys.argv[2], sys.argv[3], Path(sys.argv[4]))
