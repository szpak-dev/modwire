from typing import Self

from pydantic import ConfigDict, Field, model_validator

from ....shared.failures.models.modwire_error_code import ModwireErrorCode
from ....shared.values.models.value_model import ValueModel


class ExtractorFailureDocument(ValueModel):
    """The strict failure document emitted by native extractor entrypoints."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, validate_default=True)
    code: ModwireErrorCode
    language: str = Field(min_length=1)
    path: str = Field(min_length=1)
    line: int = Field(ge=1)
    column: int = Field(ge=1)
    diagnostic: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_code(self) -> Self:
        if self.code is not ModwireErrorCode.SOURCE_PARSE:
            raise ValueError("An extractor failure document must report a source parse error.")
        return self
