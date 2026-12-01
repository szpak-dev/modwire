from ....shared.code.models.callables.source_signature_kind import SourceSignatureKind
from ....shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ....shared.values.models.value_model import ValueModel


class ManifestSignature(ValueModel):
    id: DeclarationIdentity
    owner_id: DeclarationIdentity
    kind: SourceSignatureKind
