from typing import Literal

from pydantic import BaseModel, ConfigDict


class ExtractorExecutionFailure(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    type: Literal["ExtractorExecutionError"]
    language: str
    diagnostic: str
    exit_code: int
