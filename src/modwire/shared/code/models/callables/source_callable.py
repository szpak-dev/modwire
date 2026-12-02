from typing import Annotated, Self

from pydantic import Field, model_validator

from ....values.models.string_reference import StringReference
from ....values.models.value_reference import ValueReference
from ..declarations.declaration_identity import DeclarationIdentity
from ..declarations.source_placement import SourcePlacement
from ..declarations.source_symbol import SourceSymbol
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..source_types.observation import SourceTypeObservation
from ..source_types.type_parameter import SourceTypeParameter
from ..sources.file_id import FileId
from .source_callable_kind import SourceCallableKind
from .source_callable_role import SourceCallableRole
from .source_overload_group_identity import SourceOverloadGroupIdentity
from .source_parameter import SourceParameter
from .source_standalone_callable import SourceStandaloneCallable
from .source_unsupported_parameter import SourceUnsupportedParameter


class SourceCallable(SourceSymbol):
    declaration_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Identity of this declaration in its exact source capture."
    )
    source_id: Annotated[FileId, StringReference()] = Field(description="Canonical identity of the source file.")
    qualified_name: str = Field(description="Qualified name within the source language and lexical scope.")
    kind: SourceCallableKind = Field(description="Language-neutral category of the callable.")
    placement: Annotated[SourcePlacement, ValueReference()] = Field(
        description="Lexical scope and namespace membership of this observation."
    )
    line_start: int = Field(description="First source line of the observation, counted from one.")
    line_end: int = Field(description="Last source line of the observation, counted from one.")
    parameters: tuple[
        Annotated[SourceParameter | SourceUnsupportedParameter, Field(discriminator="kind"), ValueReference()], ...
    ] = Field(description="Parameters in source order, including explicit unsupported observations.")
    return_type: Annotated[SourceTypeObservation, ValueReference()] = Field(
        description="Observed return type, including explicit absent or unsupported states."
    )
    type_parameters: tuple[SourceTypeParameter, ...] = Field(description="Declared type parameters in source order.")
    role: SourceCallableRole = Field(description="Role of this observation in its owning declaration.")
    overload: Annotated[
        SourceStandaloneCallable | SourceOverloadGroupIdentity, Field(discriminator="membership_kind"), ValueReference()
    ] = Field(description="Standalone state or exact overload-group identity.")
    decorators: tuple[str, ...] = Field(
        default_factory=tuple, description="Authored decorator expressions in source order."
    )
    docstring: str = Field(default="", description="Extracted documentation text, empty when absent.")

    @model_validator(mode="after")
    def validate_declaration_identity(self) -> Self:
        if self.declaration_id.source_id != self.source_id:
            raise CodeValidationError(CodeViolation.FOREIGN_CALLABLE_DECLARATION, self.qualified_name)
        if self.declaration_id.qualified_name != self.qualified_name:
            raise CodeValidationError(CodeViolation.INCONSISTENT_CALLABLE_NAME, self.qualified_name)
        if self.declaration_id.family is not self.kind.declaration_family:
            raise CodeValidationError(CodeViolation.INCONSISTENT_CALLABLE_FAMILY, self.qualified_name)
        return self
