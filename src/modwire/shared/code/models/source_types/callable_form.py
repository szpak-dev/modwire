from typing import Annotated, Literal

from pydantic import Field

from ....values.models.value_reference import ValueReference
from ..callables.source_parameter_metadata import SourceParameterMetadata
from ..callables.source_unsupported_parameter_metadata import SourceUnsupportedParameterMetadata
from ..immutable_code_value import ImmutableCodeValue
from .callable_parameter_mode import SourceCallableTypeParameterMode
from .kind import SourceTypeKind


class SourceCallableTypeForm(ImmutableCodeValue):
    kind: Literal[SourceTypeKind.CALLABLE]
    parameter_mode: SourceCallableTypeParameterMode
    parameter_metadata: tuple[
        Annotated[
            SourceParameterMetadata | SourceUnsupportedParameterMetadata, ValueReference(), Field(discriminator="kind")
        ],
        ...,
    ]
