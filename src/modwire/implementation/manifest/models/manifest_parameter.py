from typing import Annotated

from pydantic import Field

from ....shared.code.models.callables.source_parameter_metadata import SourceParameterMetadata
from ....shared.code.models.callables.source_unsupported_parameter import SourceUnsupportedParameter
from ....shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ....shared.values.models.value_model import ValueModel


class ManifestParameter(ValueModel):
    id: str = Field(description="Stable identity of this record.")
    owner_id: DeclarationIdentity = Field(description="Identity of the declaration owning this record.")
    position: int = Field(ge=0, description="Zero-based parameter position in the owning signature.")
    metadata: Annotated[SourceParameterMetadata | SourceUnsupportedParameter, Field(discriminator="kind")] = Field(
        description="Observed parameter metadata or an explicit unsupported-parameter observation."
    )
