from functools import cached_property
from threading import Lock

from pydantic import ConfigDict, TypeAdapter
from wireup import injectable

from ....extraction.extractors.models.parsed_source_file import ParsedSourceFile
from ....shared.code.models.immutable_code_record import ImmutableCodeRecord
from ....shared.code.models.immutable_code_value import ImmutableCodeValue
from ....shared.code.models.sources.file_id import FileId
from ....shared.values.models.value_reuse import ValueReuse
from .indexed_source_decoder import IndexedSourceDecoder
from .indexed_source_record import IndexedSourceRecord
from .json_source_decoder import JsonSourceDecoder
from .source_output_decoder import SourceOutputDecoder


@injectable
class ExtractorBatchOutputReader:
    def __init__(self) -> None:
        self.adapter_lock = Lock()

    @cached_property
    def records(self) -> TypeAdapter[tuple[FileId, ParsedSourceFile]]:
        return TypeAdapter(tuple[FileId, ParsedSourceFile], config=ConfigDict(cache_strings="keys"))

    @cached_property
    def indexed_records(self) -> TypeAdapter[IndexedSourceRecord]:
        adapter = TypeAdapter(IndexedSourceRecord)
        adapter.rebuild()
        return adapter

    def create(self, reuse: ValueReuse[ImmutableCodeValue | ImmutableCodeRecord]) -> SourceOutputDecoder:
        if reuse.indexed:
            with self.adapter_lock:
                indexed = self.indexed_records
            return IndexedSourceDecoder(indexed, reuse)
        with self.adapter_lock:
            records = self.records
        return JsonSourceDecoder(records, reuse)
