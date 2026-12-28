from typing import Annotated, Literal

from pydantic import Field

from ....values.models.string_reference import StringReference
from ....values.models.value_reference import ValueReference
from ..declarations.source_resolved_target import SourceResolvedTarget
from ..declarations.source_unresolved_target import SourceUnresolvedTarget
from ..immutable_code_value import ImmutableCodeValue
from .kind import SourceTypeKind


class SourceNamedTypeForm(ImmutableCodeValue):
    kind: Literal[SourceTypeKind.NAMED] = Field(description="Discriminator identifying the represented variant.")
    name: Annotated[str, StringReference(), Field(min_length=1)] = Field(description="Name observed in the source.")
    target: Annotated[
        Annotated[SourceResolvedTarget | SourceUnresolvedTarget, Field(discriminator="kind")], ValueReference()
    ] = Field(description="Proven declaration in this source capture or the reason it remains unresolved.")
