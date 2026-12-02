from typing import Self

from pydantic import Field, model_validator

from ....shared.code.models.dependencies.source_dependency_kind import SourceDependencyKind
from ....shared.code.models.dependencies.source_dependency_resolution import SourceDependencyResolution
from ....shared.values.models.value_model import ValueModel
from .implementation_manifest_validation_error import ImplementationManifestValidationError
from .implementation_manifest_violation import ImplementationManifestViolation
from .manifest_dependency_target_kind import ManifestDependencyTargetKind


class ManifestDependency(ValueModel):
    source_id: str = Field(description="Canonical identity of the source file.")
    target_kind: ManifestDependencyTargetKind = Field(
        description="Whether the dependency target is a source file or an external reference."
    )
    target: str = Field(description="Target source identity or external reference, interpreted by target_kind.")
    specifier: str = Field(description="Authored import or dependency specifier.")
    resolution: SourceDependencyResolution = Field(description="Resolution state of the observed dependency or call.")
    kind: SourceDependencyKind = Field(description="Discriminator identifying the represented variant.")

    @model_validator(mode="after")
    def validate_relation_kind(self) -> Self:
        if self.kind is not SourceDependencyKind.IMPORTS:
            raise ImplementationManifestValidationError(
                ImplementationManifestViolation.NON_IMPORT_MANIFEST_DEPENDENCY, self.source_id
            )
        return self
