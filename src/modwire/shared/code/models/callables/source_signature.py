from typing import Annotated, Self

from pydantic import Field, model_validator

from ....values.models.value_model import ValueModel
from ....values.models.value_reference import ValueReference
from ..declarations.declaration_family import DeclarationFamily
from ..declarations.declaration_identity import DeclarationIdentity
from ..declarations.source_placement import SourcePlacement
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..source_types.observation import SourceTypeObservation
from ..source_types.type_parameter import SourceTypeParameter
from .source_parameter import SourceParameter
from .source_signature_kind import SourceSignatureKind
from .source_unsupported_parameter import SourceUnsupportedParameter


class SourceSignature(ValueModel):
    declaration_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Identity of this declaration in its exact source capture."
    )
    owner_declaration_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Identity of the declaration owning this member."
    )
    kind: SourceSignatureKind = Field(description="Discriminator identifying the represented variant.")
    parameters: tuple[
        Annotated[SourceParameter | SourceUnsupportedParameter, Field(discriminator="kind"), ValueReference()], ...
    ] = Field(description="Parameters in source order, including explicit unsupported observations.")
    return_type: Annotated[SourceTypeObservation, ValueReference()] = Field(
        description="Observed return type, including explicit absent or unsupported states."
    )
    type_parameters: tuple[SourceTypeParameter, ...] = Field(description="Declared type parameters in source order.")
    line_start: int = Field(ge=1, description="First source line of the observation, counted from one.")
    line_end: int = Field(ge=1, description="Last source line of the observation, counted from one.")
    placement: Annotated[SourcePlacement, ValueReference()] = Field(
        description="Lexical scope and namespace membership of this observation."
    )

    @model_validator(mode="after")
    def validate_span(self) -> Self:
        if self.line_end < self.line_start or self.declaration_id.family is not DeclarationFamily.SIGNATURE:
            raise CodeValidationError(CodeViolation.INVALID_SIGNATURE, self.declaration_id.canonical())
        if self.declaration_id.source_id != self.owner_declaration_id.source_id:
            raise CodeValidationError(CodeViolation.FOREIGN_MEMBER_OWNER, self.declaration_id.canonical())
        return self
