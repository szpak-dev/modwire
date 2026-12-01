from typing import Annotated, Self

from pydantic import Field, model_validator

from ....values.models.string_reference import StringReference
from ....values.models.value_model import ValueModel
from ....values.models.value_reference import ValueReference
from ..declarations.declaration_family import DeclarationFamily
from ..declarations.declaration_identity import DeclarationIdentity
from ..declarations.source_file_scope import SourceFileScope
from ..declarations.source_placement import SourcePlacement
from ..declarations.source_resolved_target import SourceResolvedTarget
from ..declarations.source_unresolved_target import SourceUnresolvedTarget
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation


class SourceCallableAlias(ValueModel):
    declaration_id: Annotated[DeclarationIdentity, ValueReference()]
    name: Annotated[str, StringReference(), Field(min_length=1)]
    placement: Annotated[SourcePlacement, ValueReference()]
    owner: Annotated[
        SourceFileScope | SourceResolvedTarget | SourceUnresolvedTarget, Field(discriminator="kind"), ValueReference()
    ]
    target_reference: Annotated[str, StringReference(), Field(min_length=1)]
    target: Annotated[SourceResolvedTarget | SourceUnresolvedTarget, Field(discriminator="kind"), ValueReference()]
    line_start: int = Field(ge=1)
    line_end: int = Field(ge=1)

    @model_validator(mode="after")
    def validate_identity(self) -> Self:
        if self.declaration_id.family is not DeclarationFamily.CALLABLE_ALIAS or self.line_end < self.line_start:
            raise CodeValidationError(CodeViolation.INVALID_CALLABLE_ALIAS, self.name)
        return self
