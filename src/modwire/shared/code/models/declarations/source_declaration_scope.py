from typing import Annotated, Literal

from pydantic import Field
from pydantic.dataclasses import dataclass

from ....values.models.value_model import ValueModel
from ....values.models.value_reference import ValueReference
from ..immutable_code_record import ImmutableCodeRecord
from .declaration_identity import DeclarationIdentity
from .source_scope_kind import SourceScopeKind


@dataclass(slots=True, kw_only=True, config=ValueModel.model_config)
class SourceDeclarationScope(ImmutableCodeRecord):
    """Lexical scope owned by a source declaration."""

    kind: Literal[SourceScopeKind.DECLARATION] = Field(
        default=SourceScopeKind.DECLARATION, description="Discriminator identifying the represented variant."
    )
    declaration_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Identity of this declaration in its exact source capture."
    )
