from pydantic import Field

from ....shared.values.models.value_model import ValueModel
from .manifest_annotation_role import ManifestAnnotationRole


class ManifestAnnotation(ValueModel):
    target_id: str = Field(description="Canonical identity of the record to which this evidence belongs.")
    role: ManifestAnnotationRole = Field(description="Role of this observation in its owning declaration.")
    expression: str = Field(description="Source expression retained for this observation.")
