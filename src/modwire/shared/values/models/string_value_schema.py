from pydantic import GetCoreSchemaHandler
from pydantic_core import CoreSchema, core_schema


class StringValueSchema:
    def __call__(self, source_type: type[str], handler: GetCoreSchemaHandler) -> CoreSchema:
        value = core_schema.no_info_after_validator_function(
            source_type, core_schema.str_schema(), metadata={"modwire_string_constructor": source_type}
        )
        return core_schema.json_or_python_schema(
            json_schema=value,
            python_schema=core_schema.union_schema([core_schema.is_instance_schema(source_type), value]),
        )
