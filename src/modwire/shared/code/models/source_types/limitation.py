from typing import Annotated

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from ..inventories.inventory_source_location import InventorySourceLocation
from .limitation_kind import SourceTypeLimitationKind
from .observed_type_syntax import SourceObservedTypeSyntax
from .unavailable_type_syntax import SourceUnavailableTypeSyntax
from .whole_payload_slot_location import SourceWholePayloadSlotLocation


class SourceTypeLimitation(ImmutableCodeValue):
    node_path: tuple[Annotated[int, Field(ge=0)], ...]
    reason: SourceTypeLimitationKind
    location: Annotated[InventorySourceLocation | SourceWholePayloadSlotLocation, Field(discriminator="kind")]
    syntax: Annotated[SourceObservedTypeSyntax | SourceUnavailableTypeSyntax, Field(discriminator="kind")]
