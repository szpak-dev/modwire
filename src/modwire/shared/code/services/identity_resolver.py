from dataclasses import dataclass

from wireup import injectable

from ..contracts.identity_resolver import IdentityResolver
from ..models.failures.code_validation_error import CodeValidationError
from ..models.failures.code_violation import CodeViolation
from ..models.sources.file_id import FileId
from ..models.sources.import_identity import ImportIdentity


@injectable(as_type=IdentityResolver)
@dataclass(frozen=True)
class SourceIdentityResolver(IdentityResolver):
    def parts(self, value: str) -> tuple[str, ...]:
        return tuple(part for part in value.replace("\\", "/").split("/") if part and part != ".")

    def relative(self, root: str, path: str) -> tuple[str, ...]:
        root_parts = self.parts(root)
        path_parts = self.parts(path)
        if path_parts[: len(root_parts)] != root_parts:
            raise CodeValidationError(CodeViolation.SOURCE_OUTSIDE_ROOT, path)
        return path_parts[len(root_parts) :]

    def file_id(self, root: str, path: str) -> FileId:
        return FileId("/".join(self.relative(root, path)))

    def import_identity(self, root: str, path: str) -> ImportIdentity:
        relative = list(self.relative(root, path))
        name, separator, _ = relative[-1].rpartition(".")
        if separator:
            relative[-1] = name
        return ImportIdentity("/".join(relative))
