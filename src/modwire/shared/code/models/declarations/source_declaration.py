from typing import Annotated, Self

from pydantic import Field, model_validator

from ....values.models.value_reference import ValueReference
from ..callables.source_class_method import SourceClassMethod
from ..callables.source_signature import SourceSignature
from ..callables.source_signature_kind import SourceSignatureKind
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..inventories.member_inventory_coverage import MemberInventoryCoverage
from ..source_types.kind import SourceTypeKind
from ..source_types.type_parameter import SourceTypeParameter
from ..values.source_class_property import SourceClassProperty
from ..values.source_property_payload_kind import SourcePropertyPayloadKind
from .declaration_identity import DeclarationIdentity
from .source_alias_declaration_payload import SourceAliasDeclarationPayload
from .source_binding_kind import SourceBindingKind
from .source_declaration_payload_kind import SourceDeclarationPayloadKind
from .source_object_alias_declaration_payload import SourceObjectAliasDeclarationPayload
from .source_ordinary_declaration_payload import SourceOrdinaryDeclarationPayload
from .source_placement import SourcePlacement
from .source_signature_alias_declaration_payload import SourceSignatureAliasDeclarationPayload
from .source_symbol import SourceSymbol
from .source_symbol_kind import SourceSymbolKind


class SourceDeclaration(SourceSymbol):
    declaration_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Identity of this declaration in its exact source capture."
    )
    kind: SourceSymbolKind = Field(description="Discriminator identifying the represented variant.")
    placement: Annotated[SourcePlacement, ValueReference()] = Field(
        description="Lexical scope and namespace membership of this observation."
    )
    inventory: Annotated[MemberInventoryCoverage, ValueReference()] = Field(
        description="Completeness evidence for the observed inventory."
    )
    type_parameters: tuple[SourceTypeParameter, ...] = Field(description="Declared type parameters in source order.")
    payload: Annotated[
        SourceOrdinaryDeclarationPayload
        | SourceAliasDeclarationPayload
        | SourceObjectAliasDeclarationPayload
        | SourceSignatureAliasDeclarationPayload,
        Field(discriminator="kind"),
        ValueReference(),
    ] = Field(description="Declaration-specific payload selected by its kind.")
    methods: tuple[SourceClassMethod, ...] = Field(
        default_factory=tuple, description="Observed methods in this inventory."
    )
    abstract_methods: tuple[SourceClassMethod, ...] = Field(
        default_factory=tuple, description="Observed abstract methods in this inventory."
    )
    properties: tuple[SourceClassProperty, ...] = Field(
        default_factory=tuple, description="Observed properties in this inventory."
    )
    signatures: tuple[SourceSignature, ...] = Field(
        default_factory=tuple, description="Observed signatures in this inventory."
    )

    @model_validator(mode="after")
    def validate_members(self) -> Self:
        if not (self.methods or self.abstract_methods or self.properties or self.signatures):
            return self
        identities: set[DeclarationIdentity] = set()
        for members in (self.methods, self.abstract_methods, self.properties, self.signatures):
            for item in members:
                if (
                    item.owner_declaration_id is not self.declaration_id
                    and item.owner_declaration_id != self.declaration_id
                ):
                    raise CodeValidationError(CodeViolation.INCONSISTENT_MEMBER_OWNER, self.name)
                identities.add(item.declaration_id)
        if len(self.methods) + len(self.abstract_methods) + len(self.properties) + len(self.signatures) != len(
            identities
        ):
            raise CodeValidationError(CodeViolation.DUPLICATE_MEMBER_IDENTITY, self.name)
        for property_ in self.properties:
            if property_.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER:
                form = property_.type.root.form
                if (
                    self.kind is not SourceSymbolKind.ENUM
                    or form.kind is not SourceTypeKind.NAMED
                    or form.target.kind is not SourceBindingKind.RESOLVED
                    or form.target.declaration_id != self.declaration_id
                    or form.name != self.name
                    or property_.type.root.children
                ):
                    raise CodeValidationError(CodeViolation.INVALID_PROPERTY_PAYLOAD, property_.name)
        return self

    @model_validator(mode="after")
    def validate_inventory(self) -> Self:
        self.inventory.methods.validate_item_count(len(self.methods))
        self.inventory.abstract_methods.validate_item_count(len(self.abstract_methods))
        self.inventory.properties.validate_item_count(len(self.properties))
        self.inventory.signatures.validate_item_count(len(self.signatures))
        return self

    @model_validator(mode="after")
    def validate_payload(self) -> Self:
        is_alias = self.kind is SourceSymbolKind.TYPE_ALIAS
        ordinary = self.payload.kind is SourceDeclarationPayloadKind.ORDINARY
        if is_alias == ordinary:
            raise CodeValidationError(CodeViolation.INVALID_DECLARATION_PAYLOAD, self.name)
        if self.payload.kind is SourceDeclarationPayloadKind.ALIAS and (
            self.methods or self.abstract_methods or self.properties or self.signatures
        ):
            raise CodeValidationError(CodeViolation.INVALID_DECLARATION_PAYLOAD, self.name)
        if self.payload.kind is SourceDeclarationPayloadKind.SIGNATURE_ALIAS:
            if (
                self.methods
                or self.abstract_methods
                or self.properties
                or len(self.signatures) != 1
                or self.signatures[0].kind is SourceSignatureKind.INDEX
            ):
                raise CodeValidationError(CodeViolation.INVALID_DECLARATION_PAYLOAD, self.name)
        return self
