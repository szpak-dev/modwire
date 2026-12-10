import os
import stat
from dataclasses import dataclass
from pathlib import Path

from wireup import injectable

from ....shared.code.contracts.path_matcher import PathMatcher
from ....shared.code.models.sources.scan_policy import ScanPolicy
from ..domain import FileSelection
from ..models.file_discovery import FileDiscovery
from ..models.file_scan_limit import FileScanLimit
from ..models.invalid_source_root_error import InvalidSourceRootError
from ..models.source_access_error import SourceAccessError


@injectable
@dataclass(frozen=True)
class FileScanner:
    paths: PathMatcher

    def resolve_root(self, root: str) -> Path:
        if "\0" in root:
            raise InvalidSourceRootError(root)
        try:
            try:
                resolved = Path(root).resolve()
            except RuntimeError as error:
                raise SourceAccessError(root, "inspect") from error
            if not stat.S_ISDIR(resolved.stat().st_mode):
                raise InvalidSourceRootError(root)
            return resolved
        except (FileNotFoundError, NotADirectoryError) as error:
            raise InvalidSourceRootError(root) from error
        except OSError as error:
            raise SourceAccessError(root, "inspect") from error

    def discover(self, root: Path, policy: ScanPolicy, selection: FileSelection, limit: FileScanLimit) -> FileDiscovery:
        paths: list[Path] = []
        files_excluded = 0
        directories_pruned = 0
        visited_directories: set[tuple[int, int]] = set()
        try:
            for current_root, dir_names, file_names in os.walk(
                root, followlinks=policy.follow_symlinks, onerror=self.raise_access_error
            ):
                current_path = Path(current_root)
                if policy.follow_symlinks:
                    status = current_path.stat()
                    identity = (status.st_dev, status.st_ino)
                    if identity in visited_directories:
                        directories_pruned += 1
                        dir_names.clear()
                        continue
                    visited_directories.add(identity)
                included_directories: list[str] = []
                for dir_name in dir_names:
                    directory = current_path / dir_name
                    if self.is_excluded(policy, root, directory):
                        directories_pruned += 1
                    else:
                        included_directories.append(dir_name)
                if policy.follow_symlinks:
                    included_directories.sort()
                dir_names[:] = included_directories
                for file_name in file_names:
                    path = current_path / file_name
                    if selection.accepts(path):
                        if self.is_excluded(policy, root, path):
                            files_excluded += 1
                        else:
                            paths.append(path)
                            if limit is FileScanLimit.FIRST_MATCH:
                                return FileDiscovery(tuple(paths), files_excluded, directories_pruned)
        except OSError as error:
            raise SourceAccessError(str(root), "walk") from error
        return FileDiscovery(tuple(sorted(paths)), files_excluded, directories_pruned)

    def is_excluded(self, policy: ScanPolicy, root: Path, path: Path) -> bool:
        if not policy.excluded_patterns:
            return False
        relative_path = path.relative_to(root).as_posix()
        return any(
            self.paths.match(relative_path, pattern, scope=True) is not None for pattern in policy.excluded_patterns
        )

    def raise_access_error(self, error: OSError) -> None:
        raise error

    def regular_files(self, paths: tuple[Path, ...]) -> tuple[Path, ...]:
        regular: list[Path] = []
        for path in paths:
            try:
                if stat.S_ISREG(path.stat().st_mode):
                    regular.append(path)
            except OSError as error:
                raise SourceAccessError(str(path), "inspect") from error
        return tuple(regular)
