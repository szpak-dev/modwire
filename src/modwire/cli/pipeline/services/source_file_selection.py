from dataclasses import dataclass
from pathlib import Path

from ..domain import FileSelection


@dataclass(frozen=True)
class SourceFileSelection(FileSelection):
    extensions: tuple[str, ...]

    def accepts(self, path: Path) -> bool:
        return path.suffix.lower() in self.extensions
