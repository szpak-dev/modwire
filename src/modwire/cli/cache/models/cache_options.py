from typing import Self

from pydantic import Field, model_validator

from ....shared.values.models.value_model import ValueModel
from .cache_validation_error import CacheValidationError
from .cache_violation import CacheViolation


class CacheOptions(ValueModel):
    """Generic persistent-cache settings supplied by a caller."""

    directory: str = Field(description="Parent directory under which Modwire stores owned cache namespaces.")
    namespace: str = Field(description="Caller-chosen name isolating this cache from other callers and workflows.")
    max_bytes: int = Field(description="Positive capacity limit in bytes for entries in this cache namespace.")

    @model_validator(mode="after")
    def validate_state(self) -> Self:
        for value in (self.directory, self.namespace):
            if not value.strip():
                raise CacheValidationError(CacheViolation.EMPTY_CACHE_LOCATION, value)
        if self.max_bytes < 1:
            raise CacheValidationError(CacheViolation.INVALID_CACHE_CAPACITY, str(self.max_bytes))
        return self
