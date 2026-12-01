from typing import Annotated, Literal

from pydantic import Field

from ....values.models.string_reference import StringReference
from ..immutable_code_value import ImmutableCodeValue
from .syntax_kind import SourceTypeSyntaxKind


class SourceObservedTypeSyntax(ImmutableCodeValue):
    kind: Literal[SourceTypeSyntaxKind.OBSERVED]
    expression: Annotated[str, StringReference(), Field(min_length=1)]
