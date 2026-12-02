from typing import Annotated, Literal

from pydantic import Field

from ....values.models.string_reference import StringReference
from ..immutable_code_value import ImmutableCodeValue
from .source_parameter_binding_kind import SourceParameterBindingKind


class SourcePatternParameterBinding(ImmutableCodeValue):
    kind: Literal[SourceParameterBindingKind.PATTERN] = Field(
        description="Discriminator identifying the represented variant."
    )
    syntax: Annotated[str, StringReference(), Field(min_length=1)] = Field(
        description="Authored syntax associated with this observation."
    )
    bound_names: tuple[Annotated[str, StringReference(), Field(min_length=1)], ...] = Field(
        description="Names introduced by the parameter binding, in source order."
    )
