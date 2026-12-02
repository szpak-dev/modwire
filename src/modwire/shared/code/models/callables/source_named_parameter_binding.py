from typing import Annotated, Literal

from pydantic import Field

from ....values.models.string_reference import StringReference
from ..immutable_code_value import ImmutableCodeValue
from .source_parameter_binding_kind import SourceParameterBindingKind


class SourceNamedParameterBinding(ImmutableCodeValue):
    kind: Literal[SourceParameterBindingKind.NAMED] = Field(
        description="Discriminator identifying the represented variant."
    )
    name: Annotated[str, StringReference(), Field(min_length=1)] = Field(description="Name observed in the source.")
