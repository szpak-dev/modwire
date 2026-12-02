from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .source_parameter_binding_kind import SourceParameterBindingKind


class SourceAnonymousParameterBinding(ImmutableCodeValue):
    kind: Literal[SourceParameterBindingKind.ANONYMOUS] = Field(
        description="Discriminator identifying the represented variant."
    )
