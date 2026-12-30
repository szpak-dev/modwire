import hashlib
from pathlib import Path

from wireup import injectable

from ..models.source_access_error import SourceAccessError


@injectable
class FileContentReader:
    def read(self, path: Path) -> bytes:
        try:
            return path.read_bytes()
        except OSError as error:
            raise SourceAccessError(str(path), "read") from error

    def digest(self, content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()

    def read_digest(self, path: Path) -> str:
        try:
            with path.open("rb", buffering=0) as source:
                digest = hashlib.sha256()
                while block := source.read(64 * 1024):
                    digest.update(block)
                return digest.hexdigest()
        except OSError as error:
            raise SourceAccessError(str(path), "read") from error
