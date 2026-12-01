from typing import Annotated, Self

from pydantic import Field, model_validator

from ....shared.code.models.declarations.declaration_family import DeclarationFamily
from ....shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ....shared.code.models.declarations.source_conventional_visibility import SourceConventionalVisibility
from ....shared.code.models.declarations.source_modifier_kind import SourceModifierKind
from ....shared.code.models.declarations.source_no_visibility_convention import SourceNoVisibilityConvention
from ....shared.code.models.declarations.source_visibility import SourceVisibility
from ....shared.code.models.declarations.source_visibility_origin import SourceVisibilityOrigin
from ....shared.code.models.values.source_assigned_value import SourceAssignedValue
from ....shared.code.models.values.source_member_kind import SourceMemberKind
from ....shared.code.models.values.source_property_origin import SourcePropertyOrigin
from ....shared.values.models.value_model import ValueModel
from .implementation_manifest_validation_error import ImplementationManifestValidationError
from .implementation_manifest_violation import ImplementationManifestViolation


class ManifestAttribute(ValueModel):
    id: DeclarationIdentity
    owner_symbol_id: DeclarationIdentity
    name: str
    is_optional: bool
    visibility: SourceVisibility
    member_kind: SourceMemberKind
    assigned_values: tuple[SourceAssignedValue, ...] = Field(min_length=1)

    visibility_origin: SourceVisibilityOrigin
    visibility_convention: Annotated[
        SourceConventionalVisibility | SourceNoVisibilityConvention, Field(discriminator="kind")
    ]
    modifiers: tuple[SourceModifierKind, ...]
    origins: tuple[SourcePropertyOrigin, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_identity(self) -> Self:
        if self.id.family is not DeclarationFamily.PROPERTY or self.id.source_id != self.owner_symbol_id.source_id:
            raise ImplementationManifestValidationError(
                ImplementationManifestViolation.INCONSISTENT_ATTRIBUTE_IDENTITY, self.id.canonical()
            )
        return self
