from typing import Self

from pydantic import Field, model_validator

from ..declarations.source_symbol_kind import SourceSymbolKind
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..values.source_value_declaration_kind import SourceValueDeclarationKind
from ..values.source_value_scope import SourceValueScope
from .source_callable import SourceCallable
from .source_callable_kind import SourceCallableKind


class SourceCallableValue(SourceCallable):
    kind: SourceCallableKind = Field(
        default=SourceCallableKind.CALLABLE_VALUE, description="Discriminator identifying the represented variant."
    )
    declaration_kind: SourceValueDeclarationKind = Field(description="Source-language form used to declare this value.")
    value_kind: SourceSymbolKind = Field(
        default=SourceSymbolKind.VALUE_CALLABLE, description="Language-neutral category of the declared value."
    )
    scope: SourceValueScope = Field(description="Scope category of the value declaration.")

    @model_validator(mode="after")
    def validate_kind(self) -> Self:
        if self.kind is not SourceCallableKind.CALLABLE_VALUE:
            raise CodeValidationError(CodeViolation.INCONSISTENT_CALLABLE_KIND, self.qualified_name)
        if self.value_kind is not SourceSymbolKind.VALUE_CALLABLE:
            raise CodeValidationError(CodeViolation.INCONSISTENT_CALLABLE_KIND, self.qualified_name)
        return self
