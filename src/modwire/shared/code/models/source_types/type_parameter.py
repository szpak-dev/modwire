from typing import Annotated, Self

from pydantic import Field, model_validator

from ....values.models.string_reference import StringReference
from ....values.models.value_reference import ValueReference
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..immutable_code_value import ImmutableCodeValue
from .observation import SourceTypeObservation
from .type_parameter_bound_kind import SourceTypeParameterBoundKind
from .type_parameter_kind import SourceTypeParameterKind
from .type_parameter_variance import SourceTypeParameterVariance


class SourceTypeParameter(ImmutableCodeValue):
    name: Annotated[str, StringReference(), Field(min_length=1)]
    kind: SourceTypeParameterKind
    bound_kind: SourceTypeParameterBoundKind
    bounds: tuple[Annotated[SourceTypeObservation, ValueReference()], ...]
    default: Annotated[SourceTypeObservation, ValueReference()]
    variance: SourceTypeParameterVariance

    @model_validator(mode="after")
    def validate_bounds(self) -> Self:
        count = len(self.bounds)
        if (
            (self.bound_kind is SourceTypeParameterBoundKind.NONE and count != 0)
            or (self.bound_kind is SourceTypeParameterBoundKind.UPPER and count == 0)
            or (self.bound_kind is SourceTypeParameterBoundKind.CONSTRAINTS and count < 2)
        ):
            raise CodeValidationError(CodeViolation.INVALID_TYPE_PARAMETER_BOUNDS, self.name)
        return self
