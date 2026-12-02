from typing import Self

from pydantic import Field, model_validator

from ....values.models.value_model import ValueModel
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..sources.file_id import FileId
from ..sources.import_specifier import ImportSpecifier
from .source_dependency_kind import SourceDependencyKind
from .source_dependency_resolution import SourceDependencyResolution


class Edge(ValueModel):
    from_id: FileId = Field(description="Canonical identity of the importing source file.")
    to_id: FileId | None = Field(description="Canonical identity of the resolved target file, or None when unresolved.")
    specifier: ImportSpecifier = Field(description="Authored import or dependency specifier.")
    resolution: SourceDependencyResolution = Field(description="Resolution state of the observed dependency or call.")
    kind: SourceDependencyKind = Field(
        default=SourceDependencyKind.IMPORTS, description="Discriminator identifying the represented variant."
    )

    @model_validator(mode="after")
    def validate_relation_kind(self) -> Self:
        if self.kind is not SourceDependencyKind.IMPORTS:
            raise CodeValidationError(CodeViolation.NON_IMPORT_DEPENDENCY_EDGE, self.kind)
        return self
