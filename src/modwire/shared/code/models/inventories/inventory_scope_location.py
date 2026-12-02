from typing import Literal

from pydantic import Field

from ....values.models.value_model import ValueModel
from .inventory_location_kind import InventoryLocationKind


class InventoryScopeLocation(ValueModel):
    kind: Literal[InventoryLocationKind.SCOPE] = Field(
        default=InventoryLocationKind.SCOPE, description="Discriminator identifying the represented variant."
    )
