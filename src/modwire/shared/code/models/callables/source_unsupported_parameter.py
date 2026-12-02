from typing import Annotated

from pydantic import Field

from ....values.models.string_reference import StringReference
from ..inventories.inventory_source_location import InventorySourceLocation
from ..source_types.whole_payload_slot_location import SourceWholePayloadSlotLocation
from .source_unsupported_parameter_metadata import SourceUnsupportedParameterMetadata


class SourceUnsupportedParameter(SourceUnsupportedParameterMetadata):
    syntax: Annotated[str, StringReference(), Field(min_length=1)] = Field(
        description="Authored syntax associated with this observation."
    )
    location: Annotated[InventorySourceLocation | SourceWholePayloadSlotLocation, Field(discriminator="kind")] = Field(
        description="Source span or scope to which the limitation applies."
    )
    reason: Annotated[str, StringReference(), Field(min_length=1)] = Field(
        description="Reason for the reported limitation or unresolved state."
    )
