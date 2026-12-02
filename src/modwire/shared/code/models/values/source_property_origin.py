from typing import Annotated, Self

from pydantic import Field, model_validator

from ....values.models.value_reference import ValueReference
from ..declarations.source_placement import SourcePlacement
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..immutable_code_value import ImmutableCodeValue
from .source_property_origin_kind import SourcePropertyOriginKind


class SourcePropertyOrigin(ImmutableCodeValue):
    kind: SourcePropertyOriginKind = Field(description="Discriminator identifying the represented variant.")
    placement: Annotated[SourcePlacement, ValueReference()] = Field(
        description="Lexical scope and namespace membership of this observation."
    )
    line_start: int = Field(ge=1, description="First source line of the observation, counted from one.")
    line_end: int = Field(ge=1, description="Last source line of the observation, counted from one.")

    @model_validator(mode="after")
    def validate_span(self) -> Self:
        if self.line_end < self.line_start:
            raise CodeValidationError(CodeViolation.INVALID_PROPERTY_ORIGIN, self.kind.value)
        return self
