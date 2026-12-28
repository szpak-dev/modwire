from dataclasses import dataclass

from wireup import injectable

from ...shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ...shared.code.models.dependencies.dependency_graph import DependencyGraph
from ...shared.code.models.sources.file_id import FileId
from ...shared.code.models.sources.import_identity import ImportIdentity
from ...shared.code.models.sources.source_file import SourceFile
from .domain import GraphBuilder, ImportResolver


@injectable
@dataclass(frozen=True)
class DependencyApplication:
    builder: GraphBuilder
    resolver: ImportResolver

    def build(self, files: dict[FileId, SourceFile]) -> DependencyGraph:
        return self.builder.build(files)

    def resolve(
        self,
        files: dict[FileId, SourceFile],
        identities: dict[FileId, tuple[ImportIdentity, ...]],
        qualified: dict[FileId, dict[str, tuple[DeclarationIdentity, ...]]],
    ) -> dict[FileId, SourceFile]:
        return self.resolver.resolve(files, identities, qualified)
