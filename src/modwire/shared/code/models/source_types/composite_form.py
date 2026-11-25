from typing import Literal

from ..immutable_code_value import ImmutableCodeValue
from .kind import SourceTypeKind


class SourceCompositeTypeForm(ImmutableCodeValue):
    kind: Literal[
        SourceTypeKind.UNION,
        SourceTypeKind.INTERSECTION,
        SourceTypeKind.ARRAY,
        SourceTypeKind.TUPLE,
        SourceTypeKind.NULLABLE,
    ]
