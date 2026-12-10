import hashlib
from itertools import pairwise
from typing import Literal, Self

from pydantic import Field, model_validator

from ....shared.code.models.inventories.inventory_coverage import InventoryCoverage
from ....shared.code.models.inventories.inventory_status import InventoryStatus
from ....shared.code.models.sources.digest_algorithm import DigestAlgorithm
from ....shared.code.models.sources.scan_policy import ScanPolicy
from ....shared.values.models.value_model import ValueModel
from .file_entry import FileEntry
from .file_observation_identity import FileObservationIdentity
from .pipeline_validation_error import PipelineValidationError
from .pipeline_violation import PipelineViolation


class FileObservation(ValueModel):
    """Complete immutable regular-file inventory within an explicit scan policy."""

    root: str = Field(min_length=1, description="Resolved filesystem root; location is not part of content identity.")
    policy: ScanPolicy = Field(description="Effective exclusions and directory-symlink traversal policy.")
    entries: tuple[FileEntry, ...] = Field(description="Included regular files ordered by unique root-relative path.")
    coverage: InventoryCoverage = Field(
        description="Complete coverage of included regular files; excluded and pruned paths remain unobserved."
    )
    files_excluded: int = Field(
        ge=0, description="Encountered non-directory entries excluded by policy before inspecting their file type."
    )
    directories_pruned: int = Field(
        ge=0,
        description="Directories rejected before descent by exclusions or cycle pruning; descendants are unobserved.",
    )
    schema_version: Literal["modwire.file-observation.v1"] = Field(
        description="Schema defining this file observation and its canonical content identity."
    )

    @model_validator(mode="after")
    def validate_observation(self) -> Self:
        if self.coverage.status is not InventoryStatus.COMPLETE:
            raise PipelineValidationError(PipelineViolation.INCOMPLETE_FILE_OBSERVATION, self.root)
        if any(left.relative_path >= right.relative_path for left, right in pairwise(self.entries)):
            raise PipelineValidationError(PipelineViolation.NON_CANONICAL_FILE_ENTRIES, self.root)
        return self

    def identity(self) -> FileObservationIdentity:
        """Hash schema, policy, complete coverage and ordered file content, excluding root and diagnostic counts."""

        payload = self.model_dump_json(include={"schema_version", "policy", "coverage", "entries"}).encode("utf-8")
        return FileObservationIdentity.model_construct(
            schema_version=self.schema_version,
            digest_algorithm=DigestAlgorithm.SHA256,
            digest=hashlib.sha256(payload).hexdigest(),
        )
