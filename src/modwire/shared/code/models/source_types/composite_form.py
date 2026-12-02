from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .kind import SourceTypeKind


class SourceCompositeTypeForm(ImmutableCodeValue):
    kind: Literal[
        SourceTypeKind.UNION,
        SourceTypeKind.INTERSECTION,
        SourceTypeKind.ARRAY,
        SourceTypeKind.TUPLE,
        SourceTypeKind.NULLABLE,
    ] = Field(description="Discriminator identifying the represented variant.")
