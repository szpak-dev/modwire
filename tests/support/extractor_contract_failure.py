from typing import Literal

from pydantic import BaseModel, ConfigDict

from modwire.application import ExtractorContractViolation


class ExtractorContractFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    type: Literal["ExtractorContractError"]
    language: str
    diagnostic: str
    violation: ExtractorContractViolation
    duplicate_source_ids: tuple[str, ...]
    missing_source_ids: tuple[str, ...]
    unexpected_source_ids: tuple[str, ...]
