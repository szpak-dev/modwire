from collections.abc import Mapping
from pathlib import Path
from tempfile import mkdtemp

import pytest


class BaseTestCase:
    workspace: Path
    repository = Path(__file__).resolve().parents[2]

    @pytest.fixture(autouse=True)
    def _workspace(self, tmp_path: Path) -> None:
        self.workspace = tmp_path

    def fixture_source(self, path: str) -> str:
        return (self.repository / "tests/fixtures" / path).read_text(encoding="utf-8")

    def fixture_files(self, path: str) -> dict[str, str]:
        root = self.repository / "tests/fixtures" / path
        if not root.is_dir():
            raise FileNotFoundError(root)
        return {
            source.relative_to(root).as_posix(): source.read_text(encoding="utf-8")
            for source in sorted(root.rglob("*"))
            if source.is_file() and "__pycache__" not in source.parts
        }

    def write_files(self, files: Mapping[str, str]) -> None:
        for name, content in files.items():
            target = self.workspace / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")

    def project(self, files: Mapping[str, str]) -> Path:
        root = Path(mkdtemp(prefix="example-", dir=self.workspace))
        for name, content in files.items():
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        return root
