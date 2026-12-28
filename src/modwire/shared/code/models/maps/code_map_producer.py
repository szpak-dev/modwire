from typing import Self

from pydantic import Field, model_validator

from ....values.models.value_model import ValueModel
from ..capabilities.capability_coverage import CapabilityCoverage
from ..capabilities.fact_capability import FactCapability
from ..capabilities.relationship_coverage import RelationshipCoverage
from ..capabilities.relationship_family import RelationshipFamily
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from .extractor_descriptor import ExtractorDescriptor


class CodeMapProducer(ValueModel):
    modwire_version: str = Field(min_length=1, description="Version of Modwire producing these observations.")
    extractor: ExtractorDescriptor = Field(
        description="Identity and runtime of the extractor producing these observations."
    )
    capabilities: tuple[CapabilityCoverage, ...] = Field(description="Declared support for each source-fact family.")
    relationship_capabilities: tuple[RelationshipCoverage, ...] = Field(
        description="Declared relationship semantics, inventory coverage, and required evidence."
    )

    @model_validator(mode="after")
    def validate_coverage(self) -> Self:
        declared = tuple(item.capability for item in self.capabilities)
        if len(declared) != len(set(declared)):
            raise CodeValidationError(CodeViolation.DUPLICATE_FACT_CAPABILITY, "producer capabilities")
        if set(declared) != set(FactCapability):
            raise CodeValidationError(CodeViolation.INCOMPLETE_FACT_CAPABILITIES, "producer capabilities")
        summary = self.capabilities[declared.index(FactCapability.TYPE_REFERENCES)]
        if summary.status is not self.extractor.type_reference_status():
            raise CodeValidationError(CodeViolation.INCOMPLETE_FACT_CAPABILITIES, FactCapability.TYPE_REFERENCES.value)
        order = {capability: position for position, capability in enumerate(FactCapability)}
        if self.capabilities != tuple(sorted(self.capabilities, key=lambda item: order[item.capability])):
            raise CodeValidationError(CodeViolation.NON_CANONICAL_FACT_CAPABILITIES, "producer capabilities")
        relationship_declared = tuple(item.family for item in self.relationship_capabilities)
        if len(relationship_declared) != len(set(relationship_declared)):
            raise CodeValidationError(
                CodeViolation.DUPLICATE_RELATIONSHIP_CAPABILITY, "producer relationship capabilities"
            )
        if set(relationship_declared) != set(RelationshipFamily):
            raise CodeValidationError(
                CodeViolation.INCOMPLETE_RELATIONSHIP_CAPABILITIES, "producer relationship capabilities"
            )
        relationship_order = {family: position for position, family in enumerate(RelationshipFamily)}
        if self.relationship_capabilities != tuple(
            sorted(self.relationship_capabilities, key=lambda item: relationship_order[item.family])
        ):
            raise CodeValidationError(
                CodeViolation.NON_CANONICAL_RELATIONSHIP_CAPABILITIES, "producer relationship capabilities"
            )
        return self
