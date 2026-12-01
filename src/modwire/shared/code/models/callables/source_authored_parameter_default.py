from typing import Annotated, Literal

from pydantic import Field

from ....values.models.string_reference import StringReference
from ..immutable_code_value import ImmutableCodeValue
from .source_default_kind import SourceDefaultKind


class SourceAuthoredParameterDefault(ImmutableCodeValue):
    kind: Literal[SourceDefaultKind.AUTHORED]
    expression: Annotated[str, StringReference(), Field(min_length=1)]
