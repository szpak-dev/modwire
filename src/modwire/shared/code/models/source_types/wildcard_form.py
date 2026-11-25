from typing import Literal

from ..immutable_code_value import ImmutableCodeValue
from .kind import SourceTypeKind
from .wildcard_bound_kind import SourceWildcardBoundKind


class SourceWildcardTypeForm(ImmutableCodeValue):
    kind: Literal[SourceTypeKind.WILDCARD]
    bound_kind: SourceWildcardBoundKind
