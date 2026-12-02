from pydantic import Field

from ....shared.values.models.value_model import ValueModel


class ManifestFormat(ValueModel):
    id: str = Field(min_length=1, description="Stable identity of this record.")
    media_type: str = Field(min_length=1, description="Media type of documents emitted in this format.")
