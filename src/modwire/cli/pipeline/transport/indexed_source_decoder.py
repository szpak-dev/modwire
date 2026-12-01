from collections.abc import Callable
from copy import copy
from functools import cache, partial, singledispatchmethod

from pydantic import TypeAdapter, ValidationError
from pydantic_core import PydanticCustomError, SchemaValidator

from ....extraction.extractors.models.parsed_source_file import ParsedSourceFile
from ....shared.code.models.immutable_code_record import ImmutableCodeRecord
from ....shared.code.models.immutable_code_value import ImmutableCodeValue
from ....shared.code.models.sources.file_id import FileId
from ....shared.values.models.value_field_reuse import ValueFieldReuse
from ....shared.values.models.value_model import ValueModel
from ....shared.values.models.value_reuse import ValueReuse
from .indexed_source_record import IndexedSourceRecord


class IndexedSourceDecoder:
    def __init__(
        self,
        template: TypeAdapter[IndexedSourceRecord],
        reuse: ValueReuse[ImmutableCodeValue | ImmutableCodeRecord],
    ) -> None:
        self.reuse = reuse
        self.string_constructors: dict[type[str], Callable[[str], str]] = {}
        self.clear_strings: list[Callable[[], None]] = []
        schema = copy(template.core_schema)
        self.schemas: dict[int, object] = {id(template.core_schema): schema}
        self.rewrite(schema)
        self.adapter = copy(template)
        self.adapter.validator = SchemaValidator(schema, _use_prebuilt=False)
        self.schemas.clear()

    @singledispatchmethod
    def rewrite(self, schema: object) -> None:
        return

    @rewrite.register(dict)
    def rewrite_mapping(self, schema: dict[str, object]) -> None:
        for key, value in schema.items():
            schema[key] = self.clone(value)
        if "type" in schema and schema["type"] == "function-after":
            self.specialize_reuse(schema["function"], schema)
        if "metadata" in schema:
            self.specialize_metadata(schema["metadata"], schema)

    @rewrite.register(list)
    def rewrite_sequence(self, schemas: list[object]) -> None:
        for index, schema in enumerate(schemas):
            schemas[index] = self.clone(schema)

    @singledispatchmethod
    def clone(self, value: object) -> object:
        return value

    @clone.register(dict)
    def clone_mapping(self, value: dict[str, object]) -> object:
        identity = id(value)
        if identity in self.schemas:
            return self.schemas[identity]
        result = value.copy()
        self.schemas[identity] = result
        self.rewrite_mapping(result)
        return result

    @clone.register(list)
    def clone_sequence(self, value: list[object]) -> object:
        identity = id(value)
        if identity in self.schemas:
            return self.schemas[identity]
        result = value.copy()
        self.schemas[identity] = result
        self.rewrite_sequence(result)
        return result

    @singledispatchmethod
    def specialize_metadata(self, metadata: object, schema: dict[str, object]) -> None:
        return

    @specialize_metadata.register(dict)
    def specialize_metadata_mapping(self, metadata: dict[str, object], schema: dict[str, object]) -> None:
        if "modwire_index_resolver" in metadata:
            schema["function"] = {"type": "no-info", "function": self.reuse.references.__getitem__}
        if "modwire_string_constructor" in metadata:
            self.specialize_string(metadata["modwire_string_constructor"], schema)

    @singledispatchmethod
    def specialize_string(self, constructor: object, schema: dict[str, object]) -> None:
        return

    @specialize_string.register(type)
    def specialize_string_constructor(self, constructor: type[str], schema: dict[str, object]) -> None:
        if constructor not in self.string_constructors:
            cached = cache(constructor)
            self.string_constructors[constructor] = cached
            self.clear_strings.append(cached.cache_clear)
        schema["function"] = {"type": "no-info", "function": self.string_constructors[constructor]}

    @singledispatchmethod
    def specialize_reuse(self, function: object, schema: dict[str, object]) -> None:
        return

    @specialize_reuse.register(dict)
    def specialize_reuse_function(self, function: dict[str, object], schema: dict[str, object]) -> None:
        callback = function["function"]
        if callback is ImmutableCodeRecord.reuse:
            schema["type"] = "chain"
            schema["steps"] = [schema.pop("schema")]
            del schema["function"]
        elif callback is ImmutableCodeValue.reuse or callback is ValueModel.reuse:
            schema["function"] = {
                "type": "no-info",
                "function": partial(ValueModel.reuse_indexed_fields, fields=ValueFieldReuse(self.reuse)),
            }

    def read(self, document: bytes) -> tuple[FileId, ParsedSourceFile]:
        try:
            record = self.adapter.validate_json(document, context=self.reuse)
            return record.source_id, record.facts
        except IndexError as error:
            raise ValidationError.from_exception_data(
                "IndexedSourceRecord",
                [
                    {
                        "type": PydanticCustomError("value_reference", "Reference is outside this file's value table"),
                        "loc": (),
                        "input": document,
                    }
                ],
            ) from error
        finally:
            self.reuse.references.clear()
            for clear in self.clear_strings:
                clear()
