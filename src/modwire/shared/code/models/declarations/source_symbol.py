from typing import Annotated

from pydantic import Field

from ....values.models.value_model import ValueModel
from ....values.models.value_reference import ValueReference
from .source_conventional_visibility import SourceConventionalVisibility
from .source_modifier_kind import SourceModifierKind
from .source_no_visibility_convention import SourceNoVisibilityConvention
from .source_visibility import SourceVisibility
from .source_visibility_origin import SourceVisibilityOrigin


class SourceSymbol(ValueModel):
    name: str
    visibility: SourceVisibility
    visibility_origin: SourceVisibilityOrigin
    visibility_convention: Annotated[
        SourceConventionalVisibility | SourceNoVisibilityConvention, Field(discriminator="kind"), ValueReference()
    ]
    modifiers: tuple[SourceModifierKind, ...]
    line_count: int
    declaration_annotations: tuple[str, ...]
