from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .syntax_kind import SourceTypeSyntaxKind


class SourceUnavailableTypeSyntax(ImmutableCodeValue):
    kind: Literal[SourceTypeSyntaxKind.UNAVAILABLE] = Field(
        description="Discriminator identifying the represented variant."
    )
