from abc import ABC, abstractmethod

from ....extraction.extractors.models.parsed_source_file import ParsedSourceFile
from ....shared.code.models.sources.file_id import FileId


class SourceOutputDecoder(ABC):
    @abstractmethod
    def read(self, document: bytes) -> tuple[FileId, ParsedSourceFile]:
        raise NotImplementedError
