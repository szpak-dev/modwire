import hashlib
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from pydantic import BaseModel

from .models import SourceSnapshot


class RunHistory:
    def __init__(self, root: Path) -> None:
        self.root = root

    def create(self) -> Path:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S.%fZ")
        directory = self.root / f"{stamp}-{uuid4().hex[:8]}"
        directory.mkdir(parents=True, exist_ok=False)
        return directory

    def write(self, path: Path, document: BaseModel) -> None:
        temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
        with temporary.open("x", encoding="utf-8") as stream:
            stream.write(document.model_dump_json(indent=2) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)

    def snapshot(self, root: Path) -> SourceSnapshot:
        source = root / "src"
        names = subprocess.check_output(
            ["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard", "src"], text=True
        ).splitlines()
        files = {
            name: hashlib.sha256((root / name).read_bytes()).hexdigest()
            for name in sorted(set(names))
            if (root / name).is_file()
        }
        if not source.is_dir() or not files:
            raise ValueError(f"No Modwire source files in {root}")
        digest = hashlib.sha256()
        for name, value in files.items():
            digest.update(name.encode() + b"\0" + value.encode() + b"\0")
        revision = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        return SourceSnapshot(root=str(root), revision=revision, digest=digest.hexdigest(), files=files)
