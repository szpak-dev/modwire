from typing import Self

from pydantic import Field, model_validator

from ....shared.values.models.value_model import ValueModel
from .cache_stage import CacheStage
from .cache_validation_error import CacheValidationError
from .cache_violation import CacheViolation


class CacheOutcome(ValueModel):
    """Content-safe lifecycle counts for one stage of a cached operation.

    Extraction counts describe current source records. An exact code-map hit
    reports its digest-backed source-set entries as extraction hits without loading
    individual source payloads. Code-map and report counts describe one entry.
    Invalidated entries are also misses. Diagnostics include the configured
    namespace but never cache keys, source identities, or content. The reuse flag
    states whether the exact supplied source observation drove the cache operation.
    """

    stage: CacheStage = Field(description="Cache stage whose activity these counts describe.")
    namespace: str = Field(description="Cache namespace whose stage activity is reported.")
    hits: int = Field(default=0, description="Number of reusable entries found for this stage.")
    misses: int = Field(
        default=0, description="Number of entries requiring computation, including invalidated entries."
    )
    invalidated: int = Field(default=0, description="Number of unusable entries encountered, also included in misses.")
    computed: int = Field(default=0, description="Number of entries computed during this operation.")
    stored: int = Field(default=0, description="Number of entries written during this operation.")
    source_observation_reused: bool = Field(
        default=False, description="Whether the exact supplied source observation drove this operation."
    )

    @model_validator(mode="after")
    def validate_state(self) -> Self:
        if not self.namespace.strip():
            raise CacheValidationError(CacheViolation.EMPTY_CACHE_OUTCOME_NAMESPACE, self.namespace)
        for value in (self.hits, self.misses, self.invalidated, self.computed, self.stored):
            if value < 0:
                raise CacheValidationError(CacheViolation.NEGATIVE_CACHE_OUTCOME_COUNT, str(value))
        return self
