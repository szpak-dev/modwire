from .string_value_schema import StringValueSchema


class StringValue(str):
    __slots__ = ()
    __get_pydantic_core_schema__ = StringValueSchema()
