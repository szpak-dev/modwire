from typing import Literal

from ..immutable_code_value import ImmutableCodeValue
from .payload_location_kind import SourcePayloadLocationKind


class SourceWholePayloadSlotLocation(ImmutableCodeValue):
    kind: Literal[SourcePayloadLocationKind.WHOLE_SLOT]
