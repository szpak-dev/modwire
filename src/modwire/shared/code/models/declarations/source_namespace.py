from typing import Annotated

from pydantic import Field

from ....values.models.value_model import ValueModel
from ....values.models.value_reference import ValueReference
from .declaration_identity import DeclarationIdentity
from .source_namespace_kind import SourceNamespaceKind
from .source_placement import SourcePlacement


class SourceNamespace(ValueModel):
    kind: SourceNamespaceKind = Field(description="Discriminator identifying the represented variant.")
    declaration_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Identity of this declaration in its exact source capture."
    )
    placement: Annotated[SourcePlacement, ValueReference()] = Field(
        description="Lexical scope and namespace membership of this observation."
    )

    @property
    def qualified_name(self) -> str:
        """Qualified name from the namespace declaration identity."""

        return self.declaration_id.qualified_name
