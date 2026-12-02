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
    name: str = Field(description="Name observed in the source.")
    visibility: SourceVisibility = Field(description="Declared or language-default visibility.")
    visibility_origin: SourceVisibilityOrigin = Field(
        description="Evidence establishing the declared or language-default visibility."
    )
    visibility_convention: Annotated[
        SourceConventionalVisibility | SourceNoVisibilityConvention, Field(discriminator="kind"), ValueReference()
    ] = Field(description="Visibility implied by naming conventions, with an explicit absence state.")
    modifiers: tuple[SourceModifierKind, ...] = Field(description="Observed declaration modifiers.")
    line_count: int = Field(description="Number of source lines occupied by this item.")
    declaration_annotations: tuple[str, ...] = Field(description="Authored annotations attached to the declaration.")
