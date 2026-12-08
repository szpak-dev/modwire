from typing import Annotated, Literal

from pydantic import Field

from ....values.models.value_reference import ValueReference
from ..immutable_code_value import ImmutableCodeValue
from ..source_types.observation import SourceTypeObservation
from .source_property_payload_kind import SourcePropertyPayloadKind


class SourceEnumMemberPropertyPayload(ImmutableCodeValue):
    kind: Literal[SourcePropertyPayloadKind.ENUM_MEMBER] = Field(description="Proven enum membership.")
    backing_type: Annotated[SourceTypeObservation, ValueReference()] = Field(
        description="Backing type, independently of nominal enum ownership; explicit absence or unsupported evidence."
    )
