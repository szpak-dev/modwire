from pydantic import Field

from ....shared.values.models.value_model import ValueModel


class ManifestSpan(ValueModel):
    target_id: str = Field(description="Canonical identity of the record to which this evidence belongs.")
    line_start: int = Field(description="First source line of the observation, counted from one.")
    line_end: int = Field(description="Last source line of the observation, counted from one.")
