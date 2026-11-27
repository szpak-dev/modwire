from collections.abc import Callable
from typing import Annotated

from pydantic import Field, GetCoreSchemaHandler, ValidationInfo
from pydantic.json_schema import SkipJsonSchema
from pydantic_core import CoreSchema, core_schema

from .value_reference_error import ValueReferenceError
from .value_reference_violation import ValueReferenceViolation
from .value_reuse import ValueReuse


class ValueReference:
    def __get_pydantic_core_schema__(self, source_type: object, handler: GetCoreSchemaHandler) -> CoreSchema:
        value_schema = handler(source_type)
        resolved = self.resolved_schema(source_type, handler)
        document_schema = core_schema.union_schema(
            [
                core_schema.chain_schema(
                    [
                        handler.generate_schema(SkipJsonSchema[Annotated[int, Field(strict=True, ge=0)]]),
                        core_schema.with_info_plain_validator_function(self.resolve),
                        resolved,
                    ]
                ),
                value_schema,
            ],
            mode="left_to_right",
        )
        return core_schema.chain_schema(
            [
                core_schema.json_or_python_schema(
                    json_schema=document_schema,
                    python_schema=core_schema.union_schema([resolved, document_schema], mode="left_to_right"),
                ),
                core_schema.no_info_wrap_validator_function(self.validated_value, value_schema),
            ]
        )

    def validated_value(self, value: object, _handler: Callable[[object], object]) -> object:
        return value

    def resolved_schema(self, source_type: object, handler: GetCoreSchemaHandler) -> CoreSchema:
        return core_schema.is_instance_schema(source_type)

    def resolve(self, index: int, info: ValidationInfo[ValueReuse[object] | None]) -> object:
        reuse = info.context
        if reuse is None or not reuse.indexed:
            raise ValueReferenceError(ValueReferenceViolation.MISSING_CONTEXT, index)
        try:
            return reuse.references[index]
        except IndexError as error:
            raise ValueReferenceError(ValueReferenceViolation.INVALID_INDEX, index) from error
