from typing import Annotated, Literal

from pydantic import Field

from ....values.models.value_reference import ValueReference
from ..immutable_code_value import ImmutableCodeValue
from .source_anonymous_parameter_binding import SourceAnonymousParameterBinding
from .source_authored_parameter_default import SourceAuthoredParameterDefault
from .source_named_parameter_binding import SourceNamedParameterBinding
from .source_no_parameter_default import SourceNoParameterDefault
from .source_parameter_kind import SourceParameterKind
from .source_pattern_parameter_binding import SourcePatternParameterBinding


class SourceParameterMetadata(ImmutableCodeValue):
    kind: Literal[
        SourceParameterKind.POSITIONAL_ONLY,
        SourceParameterKind.POSITIONAL_OR_NAMED,
        SourceParameterKind.NAMED_ONLY,
        SourceParameterKind.VARIADIC_POSITIONAL,
        SourceParameterKind.VARIADIC_NAMED,
        SourceParameterKind.BLOCK,
        SourceParameterKind.FORWARDING,
    ] = Field(description="Discriminator identifying the represented variant.")
    binding: Annotated[
        SourceNamedParameterBinding | SourcePatternParameterBinding | SourceAnonymousParameterBinding,
        Field(discriminator="kind"),
    ] = Field(description="Observed parameter binding form.")
    default: Annotated[
        SourceNoParameterDefault | SourceAuthoredParameterDefault, Field(discriminator="kind"), ValueReference()
    ] = Field(description="Observed default value or explicit absence state.")
    is_optional: bool = Field(description="Whether the language permits this member or parameter to be omitted.")
    is_by_reference: bool = Field(description="Whether the parameter passes its argument by reference.")
