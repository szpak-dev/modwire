from typing import Annotated, Literal

from pydantic import Field

from ....values.models.string_reference import StringReference
from ..immutable_code_value import ImmutableCodeValue
from .kind import SourceTypeKind


class SourceNamedTypeForm(ImmutableCodeValue):
    kind: Literal[SourceTypeKind.NAMED]
    name: Annotated[str, StringReference(), Field(min_length=1)]
