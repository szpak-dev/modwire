from typing import Literal

from ..immutable_code_value import ImmutableCodeValue
from .syntax_kind import SourceTypeSyntaxKind


class SourceUnavailableTypeSyntax(ImmutableCodeValue):
    kind: Literal[SourceTypeSyntaxKind.UNAVAILABLE]
