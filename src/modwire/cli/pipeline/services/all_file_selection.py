from pathlib import Path

from ..domain import FileSelection


class AllFileSelection(FileSelection):
    def accepts(self, path: Path) -> bool:
        return True
