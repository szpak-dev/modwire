from typing import Annotated, Literal

from pydantic import Field

from ....values.models.string_reference import StringReference
from ..immutable_code_value import ImmutableCodeValue
from .syntax_kind import SourceTypeSyntaxKind


class SourceObservedTypeSyntax(ImmutableCodeValue):
    kind: Literal[SourceTypeSyntaxKind.OBSERVED] = Field(
        description="Discriminator identifying the represented variant."
    )
    expression: Annotated[str, StringReference(), Field(min_length=1)] = Field(
        description="Source expression retained for this observation."
    )
