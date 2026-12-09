from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class FileDiscovery:
    paths: tuple[Path, ...]
    files_excluded: int
    directories_pruned: int
