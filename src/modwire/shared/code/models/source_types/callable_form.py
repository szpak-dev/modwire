from typing import Annotated, Literal

from pydantic import Field

from ....values.models.value_reference import ValueReference
from ..callables.source_parameter_metadata import SourceParameterMetadata
from ..callables.source_unsupported_parameter_metadata import SourceUnsupportedParameterMetadata
from ..immutable_code_value import ImmutableCodeValue
from .callable_parameter_mode import SourceCallableTypeParameterMode
from .kind import SourceTypeKind


class SourceCallableTypeForm(ImmutableCodeValue):
    kind: Literal[SourceTypeKind.CALLABLE] = Field(description="Discriminator identifying the represented variant.")
    parameter_mode: SourceCallableTypeParameterMode = Field(
        description="Whether the callable type has a defined parameter list."
    )
    parameter_metadata: tuple[
        Annotated[
            SourceParameterMetadata | SourceUnsupportedParameterMetadata, Field(discriminator="kind"), ValueReference()
        ],
        ...,
    ] = Field(description="Binding and passing metadata for callable-type parameters in order.")
