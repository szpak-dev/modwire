from typing import Self

from pydantic import Field, model_validator

from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..immutable_code_value import ImmutableCodeValue
from .source_assigned_value_kind import SourceAssignedValueKind


class SourceAssignedValue(ImmutableCodeValue):
    """Language-neutral evidence observed at one class-property assignment site."""

    kind: SourceAssignedValueKind = Field(description="Discriminator identifying the represented variant.")
    expression: str = Field(description="Source expression retained for this observation.")
    reference: str = Field(description="Reference associated with the assigned value.")

    @model_validator(mode="after")
    def validate_state(self) -> Self:
        """Require the expression and reference fields appropriate to the evidence kind."""

        if self.kind in (SourceAssignedValueKind.UNASSIGNED, SourceAssignedValueKind.UNSUPPORTED):
            if self.expression or self.reference:
                raise CodeValidationError(CodeViolation.UNSUPPORTED_ASSIGNED_VALUE_EVIDENCE, self.kind)
        elif self.kind in (SourceAssignedValueKind.CALL, SourceAssignedValueKind.REFERENCE):
            if not self.expression or not self.reference:
                raise CodeValidationError(CodeViolation.INCOMPLETE_REFERENCE_VALUE_EVIDENCE, self.kind)
        elif not self.expression or self.reference:
            raise CodeValidationError(CodeViolation.INCONSISTENT_NON_REFERENCE_VALUE_EVIDENCE, self.kind)
        return self
