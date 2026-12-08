from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .source_property_payload_kind import SourcePropertyPayloadKind


class SourceOrdinaryPropertyPayload(ImmutableCodeValue):
    kind: Literal[SourcePropertyPayloadKind.ORDINARY] = Field(description="Ordinary property evidence.")
