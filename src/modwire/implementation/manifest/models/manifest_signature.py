from pydantic import Field

from ....shared.code.models.callables.source_signature_kind import SourceSignatureKind
from ....shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ....shared.values.models.value_model import ValueModel


class ManifestSignature(ValueModel):
    id: DeclarationIdentity = Field(description="Stable identity of this record.")
    owner_id: DeclarationIdentity = Field(description="Identity of the declaration owning this record.")
    kind: SourceSignatureKind = Field(description="Discriminator identifying the represented variant.")
