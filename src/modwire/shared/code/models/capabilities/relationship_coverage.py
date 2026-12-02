from typing import Self

from pydantic import Field, model_validator

from ....values.models.value_model import ValueModel
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from .capability_status import CapabilityStatus
from .fact_capability import FactCapability
from .relationship_family import RelationshipFamily


class RelationshipCoverage(ValueModel):
    """An extractor's semantic and inventory support for one static relationship family."""

    family: RelationshipFamily = Field(description="Category to which this identity or relationship belongs.")
    evidence_requirements: tuple[FactCapability, ...] = Field(
        description="Fact capabilities required to interpret this relationship family."
    )
    semantics: CapabilityStatus = Field(description="Support for interpreting the relationship meaning.")
    semantics_explanation: str = Field(
        min_length=1, description="Explanation of supported relationship semantics and their limits."
    )
    inventory: CapabilityStatus = Field(description="Completeness evidence for the observed inventory.")
    inventory_explanation: str = Field(min_length=1, description="Explanation of relationship inventory coverage.")

    @model_validator(mode="after")
    def validate_evidence_requirements(self) -> Self:
        if self.evidence_requirements != self.family.evidence_requirements:
            raise CodeValidationError(CodeViolation.NON_CANONICAL_RELATIONSHIP_EVIDENCE, self.family)
        return self
