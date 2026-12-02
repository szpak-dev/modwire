from typing import Annotated

from pydantic import Field

from ....shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ....shared.code.models.declarations.source_conventional_visibility import SourceConventionalVisibility
from ....shared.code.models.declarations.source_modifier_kind import SourceModifierKind
from ....shared.code.models.declarations.source_no_visibility_convention import SourceNoVisibilityConvention
from ....shared.code.models.declarations.source_symbol_kind import SourceSymbolKind
from ....shared.code.models.declarations.source_visibility import SourceVisibility
from ....shared.code.models.declarations.source_visibility_origin import SourceVisibilityOrigin
from ....shared.values.models.value_model import ValueModel


class ManifestSymbol(ValueModel):
    id: DeclarationIdentity = Field(description="Stable identity of this record.")
    qualified_name: str = Field(description="Qualified name within the source language and lexical scope.")
    kind: SourceSymbolKind = Field(description="Discriminator identifying the represented variant.")
    visibility: SourceVisibility = Field(description="Declared or language-default visibility.")
    visibility_origin: SourceVisibilityOrigin = Field(
        description="Evidence establishing the declared or language-default visibility."
    )
    visibility_convention: Annotated[
        SourceConventionalVisibility | SourceNoVisibilityConvention, Field(discriminator="kind")
    ] = Field(description="Visibility implied by naming conventions, with an explicit absence state.")
    modifiers: tuple[SourceModifierKind, ...] = Field(description="Observed declaration modifiers.")
