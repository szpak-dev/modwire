from typing import Self

from pydantic import Field, model_validator

from ....values.models.value_model import ValueModel
from ..capabilities.capability_status import CapabilityStatus
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..source_types.callable_parameter_mode import SourceCallableTypeParameterMode
from ..source_types.kind import SourceTypeKind
from ..source_types.tuple_element_mode import SourceTupleElementMode
from ..source_types.wildcard_bound_kind import SourceWildcardBoundKind


class ExtractorDescriptor(ValueModel):
    id: str = Field(min_length=1, description="Stable identity of this record.")
    version: str = Field(min_length=1, description="Version of the observed runtime or extractor.")
    language: str = Field(min_length=1, description="Source language identifier.")
    runtime: str = Field(min_length=1, description="Runtime identifier used to execute this extractor.")
    type_forms: dict[SourceTypeKind, CapabilityStatus] = Field(
        description="Structural forms this extractor can observe, independent of the scanned input."
    )
    named_type_arguments: CapabilityStatus = Field(description="Support for ordered arguments on named types.")
    named_type_resolution: CapabilityStatus = Field(description="Support for proving named declaration identities.")
    callable_parameter_modes: dict[SourceCallableTypeParameterMode, CapabilityStatus] = Field(
        description="Coverage of ordered and unspecified callable inputs."
    )
    tuple_element_modes: dict[SourceTupleElementMode, CapabilityStatus] = Field(
        description="Coverage of fixed and repeated tuple elements."
    )
    wildcard_bounds: dict[SourceWildcardBoundKind, CapabilityStatus] = Field(
        description="Coverage of wildcard bound directions."
    )

    @model_validator(mode="after")
    def validate_type_support(self) -> Self:
        forms = set(SourceTypeKind) - {SourceTypeKind.ABSENT, SourceTypeKind.UNSUPPORTED}
        if (
            self.type_forms.keys() != forms
            or self.callable_parameter_modes.keys() != set(SourceCallableTypeParameterMode)
            or self.tuple_element_modes.keys() != set(SourceTupleElementMode)
            or self.wildcard_bounds.keys() != set(SourceWildcardBoundKind)
        ):
            raise CodeValidationError(CodeViolation.INCOMPLETE_FACT_CAPABILITIES, self.language)
        disabled = CapabilityStatus.UNSUPPORTED
        if self.type_forms[SourceTypeKind.NAMED] is disabled and (
            self.named_type_arguments is not disabled or self.named_type_resolution is not disabled
        ):
            raise CodeValidationError(CodeViolation.OBSERVED_TYPE_WITH_UNSUPPORTED_CAPABILITY, self.language)
        for kind, modes in (
            (SourceTypeKind.CALLABLE, self.callable_parameter_modes.values()),
            (SourceTypeKind.TUPLE, self.tuple_element_modes.values()),
            (SourceTypeKind.WILDCARD, self.wildcard_bounds.values()),
        ):
            if (self.type_forms[kind] is disabled) != all(status is disabled for status in modes):
                raise CodeValidationError(CodeViolation.INCOMPLETE_FACT_CAPABILITIES, kind.value)
        self.order_coverage(self.type_forms)
        self.order_coverage(self.callable_parameter_modes)
        self.order_coverage(self.tuple_element_modes)
        self.order_coverage(self.wildcard_bounds)
        return self

    def order_coverage[Kind: str](self, coverage: dict[Kind, CapabilityStatus]) -> None:
        keys = sorted(coverage)
        if keys != list(coverage):
            for key in keys:
                coverage[key] = coverage.pop(key)

    def type_reference_status(self) -> CapabilityStatus:
        if all(status is CapabilityStatus.UNSUPPORTED for status in self.type_forms.values()):
            return CapabilityStatus.UNSUPPORTED
        features = (
            *self.type_forms.values(),
            self.named_type_arguments,
            self.named_type_resolution,
            *self.callable_parameter_modes.values(),
            *self.tuple_element_modes.values(),
            *self.wildcard_bounds.values(),
        )
        if all(status is CapabilityStatus.SUPPORTED for status in features):
            return CapabilityStatus.SUPPORTED
        return CapabilityStatus.PARTIAL
