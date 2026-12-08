from typing import Annotated, Self

from pydantic import Field, model_validator
from pydantic.dataclasses import dataclass

from ....values.models.value_model import ValueModel
from ....values.models.value_reference import ValueReference
from ..declarations.declaration_family import DeclarationFamily
from ..declarations.declaration_identity import DeclarationIdentity
from ..declarations.source_conventional_visibility import SourceConventionalVisibility
from ..declarations.source_modifier_kind import SourceModifierKind
from ..declarations.source_no_visibility_convention import SourceNoVisibilityConvention
from ..declarations.source_placement import SourcePlacement
from ..declarations.source_visibility import SourceVisibility
from ..declarations.source_visibility_origin import SourceVisibilityOrigin
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..source_types.observation import SourceTypeObservation
from .source_assigned_value import SourceAssignedValue
from .source_enum_member_property_payload import SourceEnumMemberPropertyPayload
from .source_member_kind import SourceMemberKind
from .source_ordinary_property_payload import SourceOrdinaryPropertyPayload
from .source_property_origin import SourcePropertyOrigin
from .source_property_origin_kind import SourcePropertyOriginKind
from .source_property_payload_kind import SourcePropertyPayloadKind


@dataclass(slots=True, kw_only=True, config=ValueModel.model_config)
class SourceClassProperty:
    """Observed member property with type, visibility, and assignment evidence."""

    declaration_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Identity of this declaration in its exact source capture."
    )
    owner_declaration_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Identity of the declaration owning this member."
    )
    name: str = Field(description="Name observed in the source.")
    is_optional: bool = Field(description="Whether the language permits this member or parameter to be omitted.")
    type: Annotated[SourceTypeObservation, ValueReference()] = Field(
        description="Observed type with explicit absence and unsupported states."
    )
    payload: Annotated[
        SourceOrdinaryPropertyPayload | SourceEnumMemberPropertyPayload,
        Field(discriminator="kind"),
        ValueReference(),
    ] = Field(description="Property-specific evidence; enum ownership remains on owner_declaration_id.")
    visibility: SourceVisibility = Field(description="Declared or language-default visibility.")
    visibility_origin: SourceVisibilityOrigin = Field(
        description="Evidence establishing the declared or language-default visibility."
    )
    visibility_convention: Annotated[
        SourceConventionalVisibility | SourceNoVisibilityConvention, Field(discriminator="kind"), ValueReference()
    ] = Field(description="Visibility implied by naming conventions, with an explicit absence state.")
    modifiers: tuple[SourceModifierKind, ...] = Field(description="Observed declaration modifiers.")
    origins: tuple[SourcePropertyOrigin, ...] = Field(
        min_length=1, description="Source observations contributing to this property."
    )
    member_kind: SourceMemberKind = Field(description="Language-neutral member category.")
    placement: Annotated[SourcePlacement, ValueReference()] = Field(
        description="Lexical scope and namespace membership of this observation."
    )
    assigned_values: tuple[Annotated[SourceAssignedValue, ValueReference()], ...] = Field(
        min_length=1, description="Observed assigned values and their explicit value states."
    )

    @model_validator(mode="after")
    def validate_payload(self) -> Self:
        enum_member = self.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
        for origin in self.origins:
            if (origin.kind is SourcePropertyOriginKind.ENUM_MEMBER) != enum_member:
                raise CodeValidationError(CodeViolation.INVALID_PROPERTY_PAYLOAD, self.name)
        return self

    @model_validator(mode="after")
    def validate_identity(self) -> Self:
        if self.declaration_id.family is not DeclarationFamily.PROPERTY:
            raise CodeValidationError(CodeViolation.INCONSISTENT_DECLARATION_FAMILY, self.name)
        if self.declaration_id.source_id != self.owner_declaration_id.source_id:
            raise CodeValidationError(CodeViolation.FOREIGN_MEMBER_OWNER, self.name)
        return self
