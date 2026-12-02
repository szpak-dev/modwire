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
    name: Annotated[str, StringReference(), Field(min_length=1)] = Field(description="Name observed in the source.")
    kind: SourceTypeParameterKind = Field(description="Discriminator identifying the represented variant.")
    bound_kind: SourceTypeParameterBoundKind = Field(
        description="Relationship between the type parameter or wildcard and its bounds."
    )
    bounds: tuple[Annotated[SourceTypeObservation, ValueReference()], ...] = Field(
        description="Observed type bounds in source order."
    )
    default: Annotated[SourceTypeObservation, ValueReference()] = Field(
        description="Default type argument, with explicit absence or unsupported state."
    )
    variance: SourceTypeParameterVariance = Field(description="Declared variance of the type parameter.")

    @model_validator(mode="after")
    def validate_bounds(self) -> Self:
        count = len(self.bounds)
        if (self.bound_kind is SourceTypeParameterBoundKind.NONE and count != 0) or (
            self.bound_kind is SourceTypeParameterBoundKind.UPPER and count == 0
        ):
            raise CodeValidationError(CodeViolation.INVALID_TYPE_PARAMETER_BOUNDS, self.name)
        return self
