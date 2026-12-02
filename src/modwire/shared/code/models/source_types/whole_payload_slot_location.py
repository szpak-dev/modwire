from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .payload_location_kind import SourcePayloadLocationKind


class SourceWholePayloadSlotLocation(ImmutableCodeValue):
    kind: Literal[SourcePayloadLocationKind.WHOLE_SLOT] = Field(
        description="Discriminator identifying the represented variant."
    )
