from pydantic import Field

from ....values.models.value_model import ValueModel
from .capability_status import CapabilityStatus
from .fact_capability import FactCapability


class CapabilityCoverage(ValueModel):
    """An extractor's explicit support status for one implementation fact family."""

    capability: FactCapability = Field(description="Source-fact family whose observation support is described.")
    status: CapabilityStatus = Field(description="Coverage status for the represented inventory or capability.")
    explanation: str = Field(min_length=1, description="Explanation of the declared support and its limitations.")
