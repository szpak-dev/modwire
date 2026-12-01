from typing import Annotated

from pydantic import Field

from ....values.models.string_reference import StringReference
from ..inventories.inventory_source_location import InventorySourceLocation
from ..source_types.whole_payload_slot_location import SourceWholePayloadSlotLocation
from .source_unsupported_parameter_metadata import SourceUnsupportedParameterMetadata


class SourceUnsupportedParameter(SourceUnsupportedParameterMetadata):
    syntax: Annotated[str, StringReference(), Field(min_length=1)]
    location: Annotated[InventorySourceLocation | SourceWholePayloadSlotLocation, Field(discriminator="kind")]
    reason: Annotated[str, StringReference(), Field(min_length=1)]
