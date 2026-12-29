from collections.abc import Mapping
from functools import cached_property
from itertools import chain
from typing import Annotated, Self, assert_never

from pydantic import Field, model_validator

from ....values.models.value_model import ValueModel
from ..callables.source_anonymous_callable import SourceAnonymousCallable
from ..callables.source_call import SourceCall
from ..callables.source_callable import SourceCallable
from ..callables.source_callable_alias import SourceCallableAlias
from ..callables.source_callable_value import SourceCallableValue
from ..callables.source_class_method import SourceClassMethod
from ..callables.source_function import SourceFunction
from ..callables.source_overload_group_identity import SourceOverloadGroupIdentity
from ..callables.source_overload_membership_kind import SourceOverloadMembershipKind
from ..callables.source_parameter_kind import SourceParameterKind
from ..callables.source_signature import SourceSignature
from ..callables.source_signature_kind import SourceSignatureKind
from ..callables.source_unresolved_method import SourceUnresolvedMethod
from ..declarations.declaration_family import DeclarationFamily
from ..declarations.declaration_identity import DeclarationIdentity
from ..declarations.source_binding_kind import SourceBindingKind
from ..declarations.source_declaration import SourceDeclaration
from ..declarations.source_declaration_payload_kind import SourceDeclarationPayloadKind
from ..declarations.source_declaration_relation import SourceDeclarationRelation
from ..declarations.source_member_relation import SourceMemberRelation
from ..declarations.source_member_relation_kind import SourceMemberRelationKind
from ..declarations.source_namespace import SourceNamespace
from ..declarations.source_namespace_membership import SourceNamespaceMembership
from ..declarations.source_namespace_membership_kind import SourceNamespaceMembershipKind
from ..declarations.source_no_namespace import SourceNoNamespace
from ..declarations.source_placement import SourcePlacement
from ..declarations.source_property_candidate_relation import SourcePropertyCandidateRelation
from ..declarations.source_scope_kind import SourceScopeKind
from ..declarations.source_symbol_kind import SourceSymbolKind
from ..declarations.source_unresolved_reason import SourceUnresolvedReason
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..inventories.file_inventory_coverage import FileInventoryCoverage
from ..inventories.inventory_source_location import InventorySourceLocation
from ..source_types.imported_member_form import SourceImportedMemberTypeForm
from ..source_types.kind import SourceTypeKind
from ..source_types.node import SourceTypeNode
from ..source_types.observation import SourceTypeObservation
from ..source_types.type_parameter import SourceTypeParameter
from ..values.source_class_property import SourceClassProperty
from ..values.source_property_payload_kind import SourcePropertyPayloadKind
from ..values.source_value import SourceValue
from .file_id import FileId
from .import_identity import ImportIdentity
from .source_export import SourceExport
from .source_import import SourceImport


class SourceFile(ValueModel):
    file_id: FileId = Field(description="Canonical identity of this source file.")
    import_identity: ImportIdentity = Field(
        description="Canonical import identity used to resolve references to this file."
    )
    imports: list[SourceImport] = Field(description="Observed imports in this inventory.")
    exports: list[SourceExport] = Field(
        default_factory=list[SourceExport], description="Observed exports in this inventory."
    )
    namespaces: tuple[SourceNamespace, ...] = Field(
        default_factory=tuple, description="Observed namespaces in this inventory."
    )
    declarations: tuple[SourceDeclaration, ...] = Field(
        default_factory=tuple, description="Observed declarations in this inventory."
    )
    functions: tuple[SourceFunction, ...] = Field(description="Observed functions in this inventory.")
    values: tuple[SourceValue, ...] = Field(default_factory=tuple, description="Observed values in this inventory.")
    callable_values: tuple[SourceCallableValue, ...] = Field(
        default_factory=tuple, description="Observed callable values in this inventory."
    )
    anonymous_callables: tuple[SourceAnonymousCallable, ...] = Field(
        default_factory=tuple, description="Observed anonymous callables in this inventory."
    )
    calls: tuple[SourceCall, ...] = Field(default_factory=tuple, description="Observed calls in this inventory.")
    declaration_relations: tuple[SourceDeclarationRelation, ...] = Field(
        default_factory=tuple, description="Observed declaration relations in this inventory."
    )
    unresolved_methods: tuple[SourceUnresolvedMethod, ...] = Field(
        description="Observed unresolved methods in this inventory."
    )
    callable_aliases: tuple[SourceCallableAlias, ...] = Field(
        description="Observed callable aliases in this inventory."
    )
    member_relations: tuple[
        Annotated[SourceMemberRelation | SourcePropertyCandidateRelation, Field(discriminator="kind")], ...
    ] = Field(description="Observed accessor relationships and unresolved property candidates in this inventory.")
    inventory: FileInventoryCoverage = Field(description="Completeness evidence for the observed inventory.")
    line_count: int = Field(description="Number of source lines occupied by this item.")
    code_line_count: int = Field(description="Number of source lines counted as code by the extractor.")
    public_symbol_count: int = Field(description="Number of public symbols reported by the extractor.")

    @model_validator(mode="after")
    def validate_document(self) -> Self:
        return self.validate_facts()

    def validate_facts(self) -> Self:
        self.validate_declaration_identities()
        self.validate_inventory()
        identities = {item.declaration_id: index for index, item in enumerate(self.placement_inventory)}
        evidence = self.placement_evidence()
        self.validate_placement(identities, evidence)
        self.validate_bindings(identities, evidence)
        self.validate_payload_bindings()
        return self

    def validate_declaration_identities(self) -> Self:
        declarations_by_family = (
            (self.declarations, None),
            (self.functions, DeclarationFamily.FUNCTION),
            (self.values, DeclarationFamily.VALUE),
        )
        for declarations, family in declarations_by_family:
            if family is not None and any(item.declaration_id.family is not family for item in declarations):
                raise CodeValidationError(CodeViolation.INCONSISTENT_DECLARATION_FAMILY, str(self.file_id))
        if any(self.declaration_family(item.kind) is not item.declaration_id.family for item in self.declarations):
            raise CodeValidationError(CodeViolation.INCONSISTENT_DECLARATION_KIND, str(self.file_id))
        call_ordinals: dict[DeclarationIdentity, int] = {}
        unordered: set[DeclarationIdentity] = set()
        foreign_source = False
        if self.calls:
            source = self.calls[0].source_callable_id
            last_ordinal = 0
            for item in self.calls:
                if item.source_id != self.file_id:
                    foreign_source = True
                if item.source_callable_id is not source:
                    call_ordinals[source] = last_ordinal
                    source = item.source_callable_id
                    last_ordinal = call_ordinals.get(source, 0)
                if item.ordinal <= last_ordinal:
                    unordered.add(source)
                else:
                    last_ordinal = item.ordinal
            call_ordinals[source] = last_ordinal
        if unordered:
            seen = {identity: set[int]() for identity in unordered}
            for item in self.calls:
                ordinals = seen.get(item.source_callable_id)
                if ordinals is not None:
                    if item.ordinal in ordinals:
                        raise CodeValidationError(CodeViolation.DUPLICATE_CALL, str(self.file_id))
                    ordinals.add(item.ordinal)
        if foreign_source or any(identity.source_id != self.file_id for identity in call_ordinals):
            raise CodeValidationError(CodeViolation.FOREIGN_CALL_SOURCE, str(self.file_id))
        if call_ordinals:
            for callable_ in self.canonical_callables():
                call_ordinals.pop(callable_.declaration_id, None)
                if not call_ordinals:
                    break
            if call_ordinals:
                raise CodeValidationError(CodeViolation.UNKNOWN_CALL_SOURCE_CALLABLE, str(self.file_id))
        if self.declaration_relations:
            declaration_identities = {item.declaration_id for item in self.declarations}
            if any(
                relation.source_declaration_id not in declaration_identities for relation in self.declaration_relations
            ):
                raise CodeValidationError(CodeViolation.UNKNOWN_DECLARATION_RELATION_SOURCE, str(self.file_id))
        return self

    def canonical_callables(self) -> tuple[SourceCallable, ...]:
        return self.callable_inventory

    @cached_property
    def callable_inventory(self) -> tuple[SourceCallable, ...]:
        """Observed callables ordered by declaration occurrence ordinal."""

        callables = (
            *self.functions,
            *(method for declaration in self.declarations for method in declaration.methods),
            *(method for declaration in self.declarations for method in declaration.abstract_methods),
            *self.callable_values,
            *self.anonymous_callables,
            *self.unresolved_methods,
        )
        return tuple(sorted(callables, key=lambda item: item.declaration_id.ordinal))

    @cached_property
    def imported_members(self) -> frozenset[SourceImportedMemberTypeForm]:
        return frozenset(node.form for node in self.type_nodes if node.form.kind is SourceTypeKind.IMPORTED_MEMBER)

    def member_import(self, form: SourceImportedMemberTypeForm) -> SourceImport:
        if form.import_index >= len(self.imports):
            raise CodeValidationError(CodeViolation.IMPORT_IDENTITY_INDEX_MISMATCH, str(self.file_id))
        return self.imports[form.import_index]

    @cached_property
    def enum_member_reference_candidates(self) -> frozenset[tuple[DeclarationIdentity, DeclarationIdentity]]:
        return self.enum_member_references()

    def enum_member_references(self) -> frozenset[tuple[DeclarationIdentity, DeclarationIdentity]]:
        return frozenset(
            (node.form.owner_declaration_id, node.form.member_declaration_id)
            for node in self.type_nodes
            if node.form.kind is SourceTypeKind.ENUM_MEMBER
        )

    def external_type_names(self) -> set[str]:
        return {
            node.form.name
            for node in self.type_nodes
            if node.form.kind is SourceTypeKind.NAMED
            and node.form.target.kind is SourceBindingKind.UNRESOLVED
            and node.form.target.reason is SourceUnresolvedReason.EXTERNAL
        }

    @cached_property
    def type_nodes(self) -> tuple[SourceTypeNode, ...]:
        """Distinct type nodes in child-before-parent order within this file."""

        ordered: dict[int, SourceTypeNode] = {}
        for slot in self.type_slots():
            root = slot.root
            if id(root) in ordered:
                continue
            if not root.children:
                ordered[id(root)] = root
                continue
            pending = [root]
            while pending:
                node = pending[-1]
                if id(node) in ordered:
                    pending.pop()
                    continue
                pending.extend(child for child in node.children if id(child) not in ordered)
                if pending[-1] is node:
                    ordered[id(node)] = pending.pop()
        return tuple(ordered.values())

    def validate_value_type(self, slot: SourceTypeObservation) -> SourceTypeObservation:
        if slot.root.form.kind is SourceTypeKind.NO_RESULT:
            raise CodeValidationError(CodeViolation.INVALID_NO_RESULT_POSITION, str(self.file_id))
        return slot

    def type_slots(self) -> tuple[SourceTypeObservation, ...]:
        slots: list[SourceTypeObservation] = []
        parameters: list[SourceTypeParameter] = []
        value_type = self.validate_value_type
        for callable_ in self.canonical_callables():
            slots.append(callable_.return_type)
            for argument in callable_.parameters:
                if argument.kind is not SourceParameterKind.UNSUPPORTED:
                    slots.append(value_type(argument.type))
            parameters.extend(callable_.type_parameters)
        for declaration in self.declarations:
            for property_ in declaration.properties:
                slots.append(value_type(property_.type))
            if declaration.kind is SourceSymbolKind.ENUM:
                for property_ in declaration.properties:
                    if property_.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER:
                        slots.append(value_type(property_.payload.backing_type))
            parameters.extend(declaration.type_parameters)
            if declaration.payload.kind is SourceDeclarationPayloadKind.ALIAS:
                slots.append(value_type(declaration.payload.target))
            for signature in declaration.signatures:
                if signature.kind is SourceSignatureKind.CALL:
                    slots.append(signature.return_type)
                else:
                    slots.append(value_type(signature.return_type))
                for item in signature.parameters:
                    if item.kind is not SourceParameterKind.UNSUPPORTED:
                        slots.append(value_type(item.type))
                parameters.extend(signature.type_parameters)
        for parameter in parameters:
            for bound in parameter.bounds:
                slots.append(value_type(bound))
            slots.append(value_type(parameter.default))
        for relation in self.declaration_relations:
            slots.append(value_type(relation.target_type))
        return tuple(slots)

    def declaration_placements(self) -> tuple[tuple[DeclarationIdentity, SourcePlacement], ...]:
        return tuple((item.declaration_id, item.placement) for item in self.placement_inventory)

    @cached_property
    def placement_inventory(
        self,
    ) -> tuple[
        SourceDeclaration
        | SourceNamespace
        | SourceValue
        | SourceCallable
        | SourceClassProperty
        | SourceSignature
        | SourceCallableAlias,
        ...,
    ]:
        """Observed declarations and members carrying lexical placement."""

        return (
            *self.declarations,
            *self.namespaces,
            *self.values,
            *self.canonical_callables(),
            *(member for declaration in self.declarations for member in declaration.properties),
            *(signature for declaration in self.declarations for signature in declaration.signatures),
            *self.callable_aliases,
        )

    def validate_inventory(self) -> Self:
        self.inventory.declarations.validate_item_count(len(self.declarations))
        self.inventory.functions.validate_item_count(len(self.functions))
        self.inventory.values.validate_item_count(len(self.values))
        self.inventory.callable_values.validate_item_count(len(self.callable_values))
        self.inventory.anonymous_callables.validate_item_count(len(self.anonymous_callables))
        self.inventory.namespaces.validate_item_count(len(self.namespaces))
        self.inventory.exports.validate_item_count(len(self.exports))
        self.inventory.unresolved_methods.validate_item_count(len(self.unresolved_methods))
        self.inventory.callable_aliases.validate_item_count(len(self.callable_aliases))
        self.inventory.member_relations.validate_item_count(len(self.member_relations))
        return self

    def placement_evidence(self) -> tuple[tuple[DeclarationIdentity, SourcePlacement], ...]:
        evidence: dict[int, tuple[DeclarationIdentity, SourcePlacement]] = {}
        for item in self.placement_inventory:
            placement_id = id(item.placement)
            if placement_id not in evidence:
                evidence[placement_id] = (item.declaration_id, item.placement)
        for declaration in self.declarations:
            for property_ in declaration.properties:
                for origin in property_.origins:
                    placement_id = id(origin.placement)
                    if placement_id not in evidence:
                        evidence[placement_id] = (property_.declaration_id, origin.placement)
        return tuple(evidence.values())

    def validate_placement(
        self,
        identities: dict[DeclarationIdentity, int],
        evidence: tuple[tuple[DeclarationIdentity, SourcePlacement], ...],
    ) -> Self:
        placements = self.placement_inventory
        if len(identities) != len(placements):
            raise CodeValidationError(CodeViolation.DUPLICATE_DECLARATION_IDENTITY, str(self.file_id))
        if identities:
            capture = next(iter(identities)).content_digest
            mixed_capture = False
            for identity in identities:
                if identity.source_id != self.file_id:
                    raise CodeValidationError(CodeViolation.FOREIGN_DECLARATION_IDENTITY, str(self.file_id))
                if identity.content_digest != capture:
                    mixed_capture = True
            if mixed_capture:
                raise CodeValidationError(CodeViolation.INCONSISTENT_DECLARATION_CAPTURE, str(self.file_id))
        if any(item.declaration_id.family is not DeclarationFamily.NAMESPACE for item in self.namespaces):
            raise CodeValidationError(CodeViolation.INVALID_NAMESPACE_TARGET, str(self.file_id))
        scope_parents: dict[int, int | None] = {}
        for identity, placement in evidence:
            scope = placement.lexical_scope
            scope_id = id(scope)
            if scope_id not in scope_parents:
                if scope.kind is SourceScopeKind.BLOCK:
                    if scope.end_utf8_offset <= scope.start_utf8_offset:
                        raise CodeValidationError(CodeViolation.INVALID_BLOCK_SCOPE, identity.canonical())
                    scope = scope.container
                parent: int | None = None
                if scope.kind is SourceScopeKind.DECLARATION:
                    parent = identities.get(scope.declaration_id)
                    if parent is None:
                        raise CodeValidationError(CodeViolation.UNKNOWN_LEXICAL_SCOPE, identity.canonical())
                scope_parents[scope_id] = parent
        parents = {
            index: parent
            for index in scope_parents.values()
            if index is not None
            if (parent := scope_parents[id(placements[index].placement.lexical_scope)]) is not None
        }
        for index in tuple(parents):
            if index not in parents:
                continue
            visited: set[int] = set()
            current = index
            while current in parents:
                visited.add(current)
                current = parents.pop(current)
            if current in visited:
                raise CodeValidationError(
                    CodeViolation.CYCLIC_LEXICAL_SCOPE, placements[index].declaration_id.canonical()
                )
        return self

    def validate_bindings(
        self,
        identities: dict[DeclarationIdentity, int],
        evidence: tuple[tuple[DeclarationIdentity, SourcePlacement], ...],
    ) -> Self:
        namespace_ids = {
            *(item.declaration_id for item in self.namespaces),
            *(item.declaration_id for item in self.declarations if item.kind is SourceSymbolKind.MODULE),
        }
        validated_namespaces: set[int] = set()
        previous_namespace: SourceNoNamespace | SourceNamespaceMembership | None = None
        for identity, placement in evidence:
            namespace = placement.namespace
            if namespace is previous_namespace:
                continue
            previous_namespace = namespace
            namespace_id = id(namespace)
            if namespace_id in validated_namespaces:
                continue
            validated_namespaces.add(namespace_id)
            if (
                namespace.kind is SourceNamespaceMembershipKind.MEMBER
                and namespace.target.kind is SourceBindingKind.RESOLVED
                and namespace.target.declaration_id not in namespace_ids
            ):
                raise CodeValidationError(CodeViolation.INVALID_NAMESPACE_TARGET, identity.canonical())
        for export in self.exports:
            if export.binding.kind is SourceBindingKind.RESOLVED:
                if not export.binding.declaration_ids:
                    raise CodeValidationError(CodeViolation.EMPTY_EXPORT_BINDING, export.name)
                if any(identity not in identities for identity in export.binding.declaration_ids):
                    raise CodeValidationError(CodeViolation.UNKNOWN_DECLARATION_TARGET, export.name)
        for relation in self.declaration_relations:
            if (
                relation.target.kind is SourceBindingKind.RESOLVED
                and relation.target.declaration_id not in identities
                and (
                    relation.target.declaration_id.source_id == self.file_id
                    or relation.target_type.root.form.kind is not SourceTypeKind.NAMED
                )
            ):
                raise CodeValidationError(CodeViolation.UNKNOWN_DECLARATION_TARGET, relation.target_reference)
        return self

    def model_copy(self, *, update: Mapping[str, object] | None = None, deep: bool = False) -> Self:
        copied = super().model_copy(update=update, deep=deep)
        callables_changed = (
            copied.declarations is not self.declarations
            or copied.functions is not self.functions
            or copied.callable_values is not self.callable_values
            or copied.anonymous_callables is not self.anonymous_callables
            or copied.unresolved_methods is not self.unresolved_methods
        )
        if callables_changed or copied.declaration_relations is not self.declaration_relations:
            if "type_nodes" in copied.__dict__:
                del copied.type_nodes
            if "enum_member_reference_candidates" in copied.__dict__:
                del copied.enum_member_reference_candidates
            if "imported_members" in copied.__dict__:
                del copied.imported_members
        if callables_changed:
            del copied.callable_inventory
            copied.canonical_callables()
        if (
            callables_changed
            or copied.namespaces is not self.namespaces
            or copied.values is not self.values
            or copied.callable_aliases is not self.callable_aliases
        ):
            del copied.placement_inventory
            _ = copied.placement_inventory
        return copied

    def declaration_family(self, kind: SourceSymbolKind) -> DeclarationFamily:
        if kind is SourceSymbolKind.CLASS or kind is SourceSymbolKind.RECORD or kind is SourceSymbolKind.ENUM:
            return DeclarationFamily.CLASS
        if kind is SourceSymbolKind.MODULE or kind is SourceSymbolKind.TRAIT or kind is SourceSymbolKind.TYPE_ALIAS:
            return DeclarationFamily.TYPE
        if kind is SourceSymbolKind.ABSTRACT_CLASS:
            return DeclarationFamily.ABSTRACT_CLASS
        if kind is SourceSymbolKind.INTERFACE or kind is SourceSymbolKind.ANNOTATION:
            return DeclarationFamily.INTERFACE
        if kind is SourceSymbolKind.FUNCTION:
            return DeclarationFamily.FUNCTION
        if kind is SourceSymbolKind.CALLABLE:
            return DeclarationFamily.CALLABLE
        if (
            kind is SourceSymbolKind.VALUE_CALLABLE
            or kind is SourceSymbolKind.VALUE_CLASS
            or kind is SourceSymbolKind.VALUE_LITERAL
            or kind is SourceSymbolKind.VALUE_OBJECT
            or kind is SourceSymbolKind.VALUE_UNKNOWN
        ):
            return DeclarationFamily.VALUE
        assert_never(kind)

    def validate_payload_bindings(self) -> Self:
        methods = (
            {
                item.declaration_id: item
                for declaration in self.declarations
                for item in chain(declaration.methods, declaration.abstract_methods)
            }
            if self.member_relations or self.callable_aliases
            else {}
        )
        properties = (
            {item.declaration_id: item for declaration in self.declarations for item in declaration.properties}
            if any(
                relation.kind is not SourceMemberRelationKind.PROPERTY_CANDIDATE
                and relation.target.kind is SourceBindingKind.RESOLVED
                for relation in self.member_relations
            )
            else {}
        )
        for declaration in self.declarations:
            for signature in declaration.signatures:
                if signature.line_end > self.line_count:
                    raise CodeValidationError(CodeViolation.INVALID_SIGNATURE, declaration.name)
            for property_ in declaration.properties:
                for origin in property_.origins:
                    if origin.line_end > self.line_count:
                        raise CodeValidationError(CodeViolation.INVALID_PROPERTY_ORIGIN, property_.name)
        unresolved_members: dict[DeclarationIdentity, list[InventorySourceLocation]] = {}
        candidate_declarations = (
            {item.declaration_id: item for item in self.declarations}
            if any(relation.kind is SourceMemberRelationKind.PROPERTY_CANDIDATE for relation in self.member_relations)
            else {}
        )
        for relation in self.member_relations:
            if relation.kind is SourceMemberRelationKind.PROPERTY_CANDIDATE:
                self.validate_property_candidate(relation, methods, candidate_declarations)
                if relation.owner_declaration_id not in unresolved_members:
                    unresolved_members[relation.owner_declaration_id] = []
                unresolved_members[relation.owner_declaration_id].append(relation.source_location)
                continue
            if relation.source_declaration_id not in methods:
                raise CodeValidationError(CodeViolation.INVALID_MEMBER_RELATION, str(self.file_id))
            if relation.target.kind is SourceBindingKind.RESOLVED:
                if relation.target.declaration_id not in properties:
                    raise CodeValidationError(CodeViolation.INVALID_MEMBER_RELATION, str(self.file_id))
                if (
                    methods[relation.source_declaration_id].owner_declaration_id
                    != properties[relation.target.declaration_id].owner_declaration_id
                ):
                    raise CodeValidationError(CodeViolation.INVALID_MEMBER_RELATION, str(self.file_id))
            else:
                method = methods[relation.source_declaration_id]
                if method.owner_declaration_id not in unresolved_members:
                    unresolved_members[method.owner_declaration_id] = []
                unresolved_members[method.owner_declaration_id].append(
                    InventorySourceLocation(start_line=method.line_start, end_line=method.line_end)
                )
        if unresolved_members:
            for declaration in self.declarations:
                if declaration.declaration_id in unresolved_members:
                    declaration.inventory.properties.validate_unresolved_members(
                        tuple(unresolved_members[declaration.declaration_id])
                    )
        if self.callable_aliases:
            declaration_ids = {item.declaration_id for item in self.declarations}
            callable_ids = {item.declaration_id for item in self.canonical_callables()}
            aliases = {item.declaration_id: item for item in self.callable_aliases}
            for alias in self.callable_aliases:
                if alias.line_end > self.line_count:
                    raise CodeValidationError(CodeViolation.INVALID_CALLABLE_ALIAS, alias.name)
                if alias.owner.kind is SourceBindingKind.RESOLVED:
                    if alias.owner.declaration_id not in declaration_ids:
                        raise CodeValidationError(CodeViolation.INVALID_CALLABLE_ALIAS, alias.name)
                if alias.target.kind is SourceBindingKind.RESOLVED:
                    target = alias.target.declaration_id
                    if target not in callable_ids and target not in aliases:
                        raise CodeValidationError(CodeViolation.INVALID_CALLABLE_ALIAS, alias.name)
                    if target in aliases and aliases[target].owner != alias.owner:
                        raise CodeValidationError(CodeViolation.INVALID_CALLABLE_ALIAS, alias.name)
                    if target in methods and (
                        alias.owner.kind is not SourceBindingKind.RESOLVED
                        or methods[target].owner_declaration_id != alias.owner.declaration_id
                    ):
                        raise CodeValidationError(CodeViolation.INVALID_CALLABLE_ALIAS, alias.name)
        groups: dict[SourceOverloadGroupIdentity, int] = {}
        for callable_ in self.canonical_callables():
            group = callable_.overload
            if group.membership_kind is SourceOverloadMembershipKind.GROUP:
                if (
                    group.source_id != self.file_id
                    or group.content_digest != callable_.declaration_id.content_digest
                    or group.placement != callable_.placement
                    or group.name != callable_.name
                    or group.callable_kind is not callable_.kind
                ):
                    raise CodeValidationError(CodeViolation.INVALID_OVERLOAD_GROUP, callable_.qualified_name)
                if group not in groups:
                    groups[group] = 0
                groups[group] += 1
        if any(count < 2 for count in groups.values()):
            raise CodeValidationError(CodeViolation.INVALID_OVERLOAD_GROUP, str(self.file_id))
        return self

    def validate_property_candidate(
        self,
        candidate: SourcePropertyCandidateRelation,
        methods: dict[DeclarationIdentity, SourceClassMethod],
        declarations: dict[DeclarationIdentity, SourceDeclaration],
    ) -> None:
        source = candidate.source_declaration_id
        owner = candidate.owner_declaration_id
        location = candidate.source_location
        if (
            owner not in declarations
            or source.source_id != self.file_id
            or source.content_digest != owner.content_digest
            or location.end_line > self.line_count
        ):
            raise CodeValidationError(CodeViolation.INVALID_MEMBER_RELATION, str(self.file_id))
        if source in methods:
            method = methods[source]
            if (
                method.owner_declaration_id != owner
                or location.start_line != method.line_start
                or location.end_line != method.line_end
            ):
                raise CodeValidationError(CodeViolation.INVALID_MEMBER_RELATION, str(self.file_id))
        elif source in declarations:
            scope = declarations[source].placement.lexical_scope
            container = scope.container if scope.kind is SourceScopeKind.BLOCK else scope
            if container.kind is not SourceScopeKind.DECLARATION or container.declaration_id != owner:
                raise CodeValidationError(CodeViolation.INVALID_MEMBER_RELATION, str(self.file_id))
        else:
            raise CodeValidationError(CodeViolation.INVALID_MEMBER_RELATION, str(self.file_id))
