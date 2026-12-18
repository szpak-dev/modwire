import json
from functools import cached_property
from typing import Self

from pydantic import BaseModel, ConfigDict, TypeAdapter, ValidationInfo, model_validator

from .value_field_reuse import ValueFieldReuse
from .value_reuse import ValueReuse


class ValueModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, arbitrary_types_allowed=True, validate_default=True, defer_build=True
    )

    @model_validator(mode="after")
    def reuse(self, info: ValidationInfo[ValueReuse[Self] | None]) -> Self:
        if info.context is None:
            return self
        return self.reuse_fields(info.context.field_names(self.__pydantic_fields_set__))

    def reuse_indexed_fields[T](self, fields: ValueFieldReuse[T]) -> Self:
        supplied = self.__pydantic_fields_set__
        names = fields.names
        if names is supplied:
            return self
        if names != supplied:
            names = fields.names = fields.reuse.field_names(supplied)
        return self.reuse_fields(names)

    def reuse_fields(self, supplied: set[str]) -> Self:
        object.__setattr__(self, "__pydantic_fields_set__", supplied)
        if "field_names_isolated" in self.__dict__:
            del self.field_names_isolated
        return self

    @cached_property
    def field_names_isolated(self) -> bool:
        object.__setattr__(self, "__pydantic_fields_set__", self.__pydantic_fields_set__.copy())
        return True

    @property
    def model_fields_set(self) -> set[str]:
        _ = self.field_names_isolated
        return self.__pydantic_fields_set__

    def to_json(self, *, indent: int | None = 2) -> str:
        return self.model_dump_json(indent=indent)

    def to_yaml(self) -> str:
        return self.model_dump_json(indent=2)

    def to_dict(self) -> dict[str, object]:
        return TypeAdapter(dict[str, object]).validate_json(self.model_dump_json())

    def pretty(self) -> str:
        return json.dumps(self.to_dict(), indent=2, sort_keys=True)
