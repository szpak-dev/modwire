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
    id: DeclarationIdentity = Field(description="Stable identity of this record.")
    owner_symbol_id: DeclarationIdentity = Field(description="Identity of the symbol owning this attribute.")
    name: str = Field(description="Name observed in the source.")
    is_optional: bool = Field(description="Whether the language permits this member or parameter to be omitted.")
    visibility: SourceVisibility = Field(description="Declared or language-default visibility.")
    member_kind: SourceMemberKind = Field(description="Language-neutral member category.")
    assigned_values: tuple[SourceAssignedValue, ...] = Field(
        min_length=1, description="Observed assigned values and their explicit value states."
    )

    visibility_origin: SourceVisibilityOrigin = Field(
        description="Evidence establishing the declared or language-default visibility."
    )
    visibility_convention: Annotated[
        SourceConventionalVisibility | SourceNoVisibilityConvention, Field(discriminator="kind")
    ] = Field(description="Visibility implied by naming conventions, with an explicit absence state.")
    modifiers: tuple[SourceModifierKind, ...] = Field(description="Observed declaration modifiers.")
    origins: tuple[SourcePropertyOrigin, ...] = Field(
        min_length=1, description="Source observations contributing to this property."
    )

    @model_validator(mode="after")
    def validate_identity(self) -> Self:
        if self.id.family is not DeclarationFamily.PROPERTY or self.id.source_id != self.owner_symbol_id.source_id:
            raise ImplementationManifestValidationError(
                ImplementationManifestViolation.INCONSISTENT_ATTRIBUTE_IDENTITY, self.id.canonical()
            )
        return self
