from pydantic import Field

from ....values.models.value_model import ValueModel


class ExtractorDescriptor(ValueModel):
    id: str = Field(min_length=1, description="Stable identity of this record.")
    version: str = Field(min_length=1, description="Version of the observed runtime or extractor.")
    language: str = Field(min_length=1, description="Source language identifier.")
    runtime: str = Field(min_length=1, description="Runtime identifier used to execute this extractor.")
