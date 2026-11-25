from typing import Literal

from ..immutable_code_value import ImmutableCodeValue
from .source_parameter_kind import SourceParameterKind


class SourceUnsupportedParameterMetadata(ImmutableCodeValue):
    kind: Literal[SourceParameterKind.UNSUPPORTED]
