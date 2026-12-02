from typing import Annotated, Self

from pydantic import Field, model_validator
from pydantic.dataclasses import dataclass

from ....values.models.value_model import ValueModel
from ....values.models.value_reference import ValueReference
from ..declarations.declaration_family import DeclarationFamily
from ..declarations.declaration_identity import DeclarationIdentity
from ..declarations.source_conventional_visibility import SourceConventionalVisibility
from ..declarations.source_modifier_kind import SourceModifierKind
from ..declarations.source_no_visibility_convention import SourceNoVisibilityConvention
from ..declarations.source_placement import SourcePlacement
from ..declarations.source_symbol_kind import SourceSymbolKind
from ..declarations.source_visibility import SourceVisibility
from ..declarations.source_visibility_origin import SourceVisibilityOrigin
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from .source_value_declaration_kind import SourceValueDeclarationKind
from .source_value_scope import SourceValueScope


@dataclass(slots=True, kw_only=True, config=ValueModel.model_config)
class SourceValue:
    """Observed value declaration and its source placement."""

    declaration_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Identity of this declaration in its exact source capture."
    )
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
    declaration_kind: SourceValueDeclarationKind = Field(description="Source-language form used to declare this value.")
    value_kind: SourceSymbolKind = Field(description="Language-neutral category of the declared value.")
    scope: SourceValueScope = Field(description="Scope category of the value declaration.")
    placement: Annotated[SourcePlacement, ValueReference()] = Field(
        description="Lexical scope and namespace membership of this observation."
    )

    @model_validator(mode="after")
    def validate_state(self) -> Self:
        if self.declaration_id.family is not DeclarationFamily.VALUE or not (
            self.value_kind is SourceSymbolKind.VALUE_CALLABLE
            or self.value_kind is SourceSymbolKind.VALUE_CLASS
            or self.value_kind is SourceSymbolKind.VALUE_LITERAL
            or self.value_kind is SourceSymbolKind.VALUE_OBJECT
            or self.value_kind is SourceSymbolKind.VALUE_UNKNOWN
        ):
            raise CodeValidationError(CodeViolation.INCONSISTENT_VALUE_IDENTITY_FAMILY, self.name)
        return self
