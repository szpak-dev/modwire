from abc import ABC, abstractmethod

from ...shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ...shared.code.models.dependencies.dependency_graph import DependencyGraph
from ...shared.code.models.sources.file_id import FileId
from ...shared.code.models.sources.import_identity import ImportIdentity
from ...shared.code.models.sources.source_file import SourceFile


class GraphBuilder(ABC):
    @abstractmethod
    def build(self, extracted_files: dict[FileId, SourceFile]) -> DependencyGraph:
        raise NotImplementedError


class ImportResolver(ABC):
    @abstractmethod
    def resolve(
        self,
        files: dict[FileId, SourceFile],
        identities: dict[FileId, tuple[ImportIdentity, ...]],
        qualified: dict[FileId, dict[str, tuple[DeclarationIdentity, ...]]],
    ) -> dict[FileId, SourceFile]:
        raise NotImplementedError
