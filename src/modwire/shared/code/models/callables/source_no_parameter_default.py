from typing import Literal

from ..immutable_code_value import ImmutableCodeValue
from .source_default_kind import SourceDefaultKind


class SourceNoParameterDefault(ImmutableCodeValue):
    kind: Literal[SourceDefaultKind.ABSENT]
