from typing import Literal

from ..immutable_code_value import ImmutableCodeValue
from .source_visibility_convention_kind import SourceVisibilityConventionKind


class SourceNoVisibilityConvention(ImmutableCodeValue):
    kind: Literal[SourceVisibilityConventionKind.ABSENT]
