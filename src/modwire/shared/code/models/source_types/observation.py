from typing import Annotated, Self

from pydantic import Field, model_validator

from ....values.models.value_reference import ValueReference
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..immutable_code_value import ImmutableCodeValue
from .limitation import SourceTypeLimitation
from .node import SourceTypeNode


class SourceTypeObservation(ImmutableCodeValue):
    root: Annotated[SourceTypeNode, ValueReference()] = Field(description="Root node of the observed type expression.")
    limitations: tuple[SourceTypeLimitation, ...] = Field(
        description="Explicit limitations affecting the completeness of this observation."
    )

    @model_validator(mode="after")
    def validate_limitations(self) -> Self:
        required = self.root.required_limitation_paths
        observed = {item.node_path for item in self.limitations}
        if not observed.issubset(required):
            raise CodeValidationError(CodeViolation.INVALID_TYPE_LIMITATION, str(observed - required))
        if not required.issubset(observed):
            raise CodeValidationError(CodeViolation.MISSING_TYPE_LIMITATION, str(required - observed))
        return self
