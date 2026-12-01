from typing import Literal

from ..immutable_code_value import ImmutableCodeValue
from .source_visibility import SourceVisibility
from .source_visibility_convention_kind import SourceVisibilityConventionKind


class SourceConventionalVisibility(ImmutableCodeValue):
    kind: Literal[SourceVisibilityConventionKind.NAMING]
    value: SourceVisibility
