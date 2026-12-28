from abc import ABC, abstractmethod

from ...shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ...shared.code.models.sources.file_id import FileId
from ...shared.code.models.sources.import_identity import ImportIdentity
from ...shared.code.models.sources.source_file import SourceFile
from .models.batch_config import BatchConfig
from .models.extractor_runtime import ExtractorRuntime
from .models.parsed_source_file import ParsedSourceFile


class SourceParser(ABC):
    @abstractmethod
    def extract(self, content: str, path: str, sources_root: str, source_id: FileId) -> ParsedSourceFile:
        raise NotImplementedError


class SourceExtractor(ABC):
    runtime: ExtractorRuntime
    batch_config: BatchConfig

    @abstractmethod
    def import_identities(self, files: dict[FileId, SourceFile]) -> dict[FileId, tuple[ImportIdentity, ...]]:
        raise NotImplementedError

    def qualified_type_targets(
        self, files: dict[FileId, SourceFile]
    ) -> dict[FileId, dict[str, tuple[DeclarationIdentity, ...]]]:
        return {}
