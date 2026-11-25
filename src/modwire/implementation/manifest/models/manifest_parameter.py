from typing import Annotated

from pydantic import Field

from ....shared.code.models.callables.source_parameter_metadata import SourceParameterMetadata
from ....shared.code.models.callables.source_unsupported_parameter import SourceUnsupportedParameter
from ....shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ....shared.values.models.value_model import ValueModel


class ManifestParameter(ValueModel):
    id: str
    owner_id: DeclarationIdentity
    position: int = Field(ge=0)
    metadata: Annotated[SourceParameterMetadata | SourceUnsupportedParameter, Field(discriminator="kind")]
