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
    id: DeclarationIdentity
    qualified_name: str
    kind: SourceSymbolKind
    visibility: SourceVisibility
    visibility_origin: SourceVisibilityOrigin
    visibility_convention: Annotated[
        SourceConventionalVisibility | SourceNoVisibilityConvention, Field(discriminator="kind")
    ]
    modifiers: tuple[SourceModifierKind, ...]
