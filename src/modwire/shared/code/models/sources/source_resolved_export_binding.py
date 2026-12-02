from typing import Annotated, Literal

from pydantic import Field

from ....values.models.value_model import ValueModel
from ....values.models.value_reference import ValueReference
from ..declarations.declaration_identity import DeclarationIdentity
from ..declarations.source_binding_kind import SourceBindingKind


class SourceResolvedExportBinding(ValueModel):
    kind: Literal[SourceBindingKind.RESOLVED] = Field(
        default=SourceBindingKind.RESOLVED, description="Discriminator identifying the represented variant."
    )
    declaration_ids: tuple[Annotated[DeclarationIdentity, ValueReference()], ...] = Field(
        description="Identities of declarations bound to the exported name."
    )
