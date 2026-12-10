from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from itertools import repeat
from pathlib import Path

from wireup import injectable

from ....shared.code.models.inventories.inventory_coverage import InventoryCoverage
from ....shared.code.models.inventories.inventory_status import InventoryStatus
from ....shared.code.models.sources.scan_policy import ScanPolicy
from ..models.file_entry import FileEntry
from ..models.file_observation import FileObservation
from ..models.file_scan_limit import FileScanLimit
from .all_file_selection import AllFileSelection
from .file_content_reader import FileContentReader
from .file_scanner import FileScanner


@injectable
@dataclass(frozen=True)
class FileObserver:
    scanner: FileScanner
    content: FileContentReader

    def observe(self, root: str, policy: ScanPolicy) -> FileObservation:
        resolved_root = self.scanner.resolve_root(root)
        discovery = self.scanner.discover(resolved_root, policy, AllFileSelection(), FileScanLimit.COMPLETE)
        paths = self.scanner.regular_files(discovery.paths)
        with ThreadPoolExecutor() as executor:
            entries = tuple(
                sorted(
                    executor.map(self.observe_entry, repeat(resolved_root), paths),
                    key=lambda entry: entry.relative_path,
                )
            )
        return FileObservation.model_construct(
            root=str(resolved_root),
            policy=policy,
            entries=entries,
            coverage=InventoryCoverage.model_construct(status=InventoryStatus.COMPLETE, limitations=()),
            files_excluded=discovery.files_excluded,
            directories_pruned=discovery.directories_pruned,
            schema_version="modwire.file-observation.v1",
        )

    def observe_entry(self, root: Path, path: Path) -> FileEntry:
        return FileEntry.model_construct(
            relative_path=path.relative_to(root).as_posix(), content_digest=self.content.read_digest(path)
        )
