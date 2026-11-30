from dataclasses import dataclass

from .....shared.code.models.inventories.inventory_source_location import InventorySourceLocation
from .....shared.code.models.source_types.limitation_kind import SourceTypeLimitationKind
from .....shared.code.models.source_types.observed_type_syntax import SourceObservedTypeSyntax
from .....shared.code.models.source_types.whole_payload_slot_location import SourceWholePayloadSlotLocation


@dataclass(frozen=True)
class PythonTypeLimitation:
    reason: SourceTypeLimitationKind
    location: InventorySourceLocation | SourceWholePayloadSlotLocation
    syntax: SourceObservedTypeSyntax
