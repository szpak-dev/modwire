from typing import Annotated, Literal

from pydantic import Field

from ....values.models.value_reference import ValueReference
from ..immutable_code_value import ImmutableCodeValue
from .declaration_identity import DeclarationIdentity
from .source_binding_kind import SourceBindingKind


class SourceResolvedTarget(ImmutableCodeValue):
    kind: Literal[SourceBindingKind.RESOLVED] = Field(
        default=SourceBindingKind.RESOLVED, description="Discriminator identifying the represented variant."
    )
    declaration_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Identity of this declaration in its exact source capture."
    )
