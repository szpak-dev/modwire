from dataclasses import dataclass

from pydantic import TypeAdapter

from ....extraction.extractors.models.parsed_source_file import ParsedSourceFile
from ....shared.code.models.immutable_code_record import ImmutableCodeRecord
from ....shared.code.models.immutable_code_value import ImmutableCodeValue
from ....shared.code.models.sources.file_id import FileId
from ....shared.values.models.value_reuse import ValueReuse
from .source_output_decoder import SourceOutputDecoder


@dataclass(frozen=True)
class JsonSourceDecoder(SourceOutputDecoder):
    adapter: TypeAdapter[tuple[FileId, ParsedSourceFile]]
    reuse: ValueReuse[ImmutableCodeValue | ImmutableCodeRecord]

    def read(self, document: bytes) -> tuple[FileId, ParsedSourceFile]:
        try:
            return self.adapter.validate_json(document, context=self.reuse)
        finally:
            self.reuse.references.clear()
