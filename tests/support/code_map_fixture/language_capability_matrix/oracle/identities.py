import json
from dataclasses import dataclass
from functools import cached_property

from pydantic import TypeAdapter

from modwire.application import Edge, FileId, Node, SourceFile


@dataclass(frozen=True)
class FixtureSourceIdentities:
    sources: dict[FileId, FileId]

    def authored(self, source: FileId) -> FileId:
        return next(authored for authored, canonical in self.sources.items() if canonical == source)

    def node(self, value: Node) -> Node:
        return value.model_copy(update={"id": self.sources[value.id]})

    def edge(self, value: Edge) -> Edge:
        return value.model_copy(
            update={
                "from_id": self.sources[value.from_id],
                "to_id": self.sources[value.to_id] if value.to_id is not None else None,
            }
        )

    @cached_property
    def file_id(self) -> TypeAdapter[FileId]:
        return TypeAdapter(FileId)

    def source(self, value: SourceFile) -> SourceFile:
        return SourceFile.model_validate(json.loads(value.to_json(), object_hook=self.map_identities))

    def map_identities(self, record: dict[str, object]) -> dict[str, object]:
        for key in ("file_id", "source_id", "target_file_id"):
            if key in record and record[key] is not None:
                record[key] = self.sources[self.file_id.validate_python(record[key])]
        return record
