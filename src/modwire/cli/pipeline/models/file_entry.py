from pathlib import PurePosixPath
from typing import Self

from pydantic import Field, model_validator

from ....shared.values.models.value_model import ValueModel
from .pipeline_validation_error import PipelineValidationError
from .pipeline_violation import PipelineViolation


class FileEntry(ValueModel):
    """Content evidence for one regular file, independent of source language."""

    relative_path: str = Field(min_length=1, description="Normalized POSIX path relative to the observation root.")
    content_digest: str = Field(pattern="^[0-9a-f]{64}$", description="SHA-256 digest of the exact file bytes.")

    @model_validator(mode="after")
    def validate_relative_path(self) -> Self:
        path = PurePosixPath(self.relative_path)
        if (
            path.is_absolute()
            or not path.parts
            or ".." in path.parts
            or path.as_posix() != self.relative_path
            or "\x00" in self.relative_path
        ):
            raise PipelineValidationError(PipelineViolation.NON_NORMALIZED_FILE_PATH, self.relative_path)
        return self
