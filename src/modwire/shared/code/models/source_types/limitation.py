from typing import Annotated

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from ..inventories.inventory_source_location import InventorySourceLocation
from .limitation_kind import SourceTypeLimitationKind
from .observed_type_syntax import SourceObservedTypeSyntax
from .unavailable_type_syntax import SourceUnavailableTypeSyntax
from .whole_payload_slot_location import SourceWholePayloadSlotLocation


class SourceTypeLimitation(ImmutableCodeValue):
    node_path: tuple[Annotated[int, Field(ge=0)], ...] = Field(
        description="Zero-based child indexes locating the affected node from the type root."
    )
    reason: SourceTypeLimitationKind = Field(description="Reason for the reported limitation or unresolved state.")
    location: Annotated[InventorySourceLocation | SourceWholePayloadSlotLocation, Field(discriminator="kind")] = Field(
        description="Source span or scope to which the limitation applies."
    )
    syntax: Annotated[SourceObservedTypeSyntax | SourceUnavailableTypeSyntax, Field(discriminator="kind")] = Field(
        description="Authored syntax associated with this observation."
    )
