import ast
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import cached_property, singledispatchmethod

from wireup import injectable

from ......shared.code.models.callables.source_callable_kind import SourceCallableKind
from ......shared.code.models.declarations.declaration_family import DeclarationFamily
from ......shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ......shared.code.models.declarations.source_binding_kind import SourceBindingKind
from ......shared.code.models.declarations.source_member_relation import SourceMemberRelation
from ......shared.code.models.declarations.source_member_relation_kind import SourceMemberRelationKind
from ......shared.code.models.declarations.source_property_candidate_relation import SourcePropertyCandidateRelation
from ......shared.code.models.declarations.source_resolved_target import SourceResolvedTarget
from ......shared.code.models.declarations.source_unresolved_target import SourceUnresolvedTarget
from ......shared.code.models.inventories.inventory_limitation import InventoryLimitation
from ......shared.code.models.inventories.inventory_limitation_kind import InventoryLimitationKind
from ......shared.code.models.inventories.inventory_source_location import InventorySourceLocation
from ......shared.code.models.source_types.kind import SourceTypeKind
from ......shared.code.models.values.source_class_property import SourceClassProperty
from ......shared.code.models.values.source_member_kind import SourceMemberKind
from ......shared.code.models.values.source_property_origin import SourcePropertyOrigin
from ......shared.code.models.values.source_property_origin_kind import SourcePropertyOriginKind
from ......shared.code.models.values.source_property_payload_kind import SourcePropertyPayloadKind
from ...observations.property_candidate import PythonPropertyCandidate
from ...observations.source_context import PythonSourceContext
from ...observations.source_observation import PythonSourceObservation
from ..accessors.context import PythonAccessorContext
from ..accessors.kind import PythonAccessorKind
from ..accessors.reader import PythonAccessorReader
from ..catalog import PythonSemanticCatalog
from ..contribution import PythonSemanticContribution
from ..policies.declaration_identity_factory import PythonDeclarationIdentityFactory
from ..policies.enum_reader import PythonEnumReader
from ..policies.source_type_reader import PythonSourceTypeReader
from ..properties.classifier import PythonPropertyClassifier
from ..reader import PythonSemanticContributor
from ..type_context import PythonTypeContext


@injectable(as_type=PythonSemanticContributor, qualifier="20-property")
@dataclass(frozen=True)
class PropertySemanticContributor(PythonSemanticContributor):
    properties: PythonPropertyClassifier
    identities: PythonDeclarationIdentityFactory
    types: PythonSourceTypeReader
    accessors: PythonAccessorReader
    enums: PythonEnumReader

    @cached_property
    def owner_dispatch(
        self,
    ) -> Callable[
        [ast.AST, PythonPropertyCandidate, PythonSemanticCatalog, PythonTypeContext],
        tuple[SourceResolvedTarget | SourceUnresolvedTarget, SourceMemberKind],
    ]:
        return self.owner

    @cached_property
    def class_member_kind_dispatch(self) -> Callable[[ast.stmt, PythonTypeContext], SourceMemberKind]:
        return self.class_member_kind

    @property
    def order(self) -> int:
        return 20

    def contribute(
        self, observation: PythonSourceObservation, catalog: PythonSemanticCatalog, context: PythonSourceContext
    ) -> PythonSemanticContribution:
        by_class: dict[
            DeclarationIdentity, dict[tuple[str, SourceMemberKind, SourcePropertyPayloadKind], SourceClassProperty]
        ] = {}
        member_relations: list[SourceMemberRelation | SourcePropertyCandidateRelation] = []
        active_properties: dict[tuple[ast.AST, str], DeclarationIdentity] = {}
        class_nodes = {catalog.scope_identities[item.node]: item.node for item in observation.classes}
        for candidate in observation.properties:
            if (
                candidate.target in catalog.scope_identities
                and catalog.scope_identities[candidate.target].family is DeclarationFamily.TYPE
            ):
                continue
            annotation_context = PythonTypeContext(
                context, catalog, candidate.binding_scope, frozenset()
            ).for_declaration(candidate.statement)
            accessor = self.accessors.read(PythonAccessorContext(candidate, annotation_context, active_properties))
            if accessor.kind is PythonAccessorKind.ORDINARY and candidate.statement in catalog.callable_kinds:
                continue
            owner, kind = self.owner_dispatch(candidate.target, candidate, catalog, annotation_context)
            if owner.kind is SourceBindingKind.UNRESOLVED or owner.declaration_id not in class_nodes:
                start, end = candidate.source_span
                catalog.inventory.unowned_properties.append(
                    InventoryLimitation(
                        kind=InventoryLimitationKind.UNRESOLVED_OWNERSHIP,
                        location=InventorySourceLocation(start_line=start, end_line=end),
                        description=f"Property receiver {ast.unparse(candidate.target)} has no exact source owner.",
                    )
                )
                continue
            owner_id = owner.declaration_id
            if accessor.kind is PythonAccessorKind.UNRESOLVED:
                start, end = candidate.source_span
                member_relations.append(
                    SourcePropertyCandidateRelation(
                        source_declaration_id=catalog.scope_identities[candidate.statement],
                        kind=SourceMemberRelationKind.PROPERTY_CANDIDATE,
                        owner_declaration_id=owner_id,
                        source_location=InventorySourceLocation(start_line=start, end_line=end),
                        reason=accessor.reason,
                    )
                )
                continue
            if owner_id not in by_class:
                by_class[owner_id] = {}
            properties = by_class[owner_id]
            if (
                accessor.kind is PythonAccessorKind.RESOLVED
                and accessor.relation_kind is SourceMemberRelationKind.SETTER_OF
            ):
                key = (candidate.name, kind, SourcePropertyPayloadKind.ORDINARY)
                current = properties[key]
                properties[key] = replace(
                    current,
                    origins=(
                        *current.origins,
                        SourcePropertyOrigin(
                            kind=SourcePropertyOriginKind.ACCESSOR,
                            placement=catalog.placement(candidate.binding_scope),
                            line_start=candidate.source_span[0],
                            line_end=candidate.source_span[1],
                        ),
                    ),
                )
                member_relations.append(
                    SourceMemberRelation(
                        source_declaration_id=catalog.scope_identities[candidate.statement],
                        kind=SourceMemberRelationKind.SETTER_OF,
                        target=SourceResolvedTarget(declaration_id=current.declaration_id),
                    )
                )
                continue
            identity = self.identities.create(
                context, DeclarationFamily.PROPERTY, f"{owner_id.qualified_name}.{candidate.name}", candidate.ordinal
            )
            incoming = self.properties.classify(
                candidate, identity, owner_id, kind, catalog.placement(candidate.binding_scope), annotation_context
            )
            key = (incoming.name, incoming.member_kind, incoming.payload.kind)
            properties[key] = self.merge(properties[key], incoming) if key in properties else incoming
            if accessor.kind is PythonAccessorKind.RESOLVED:
                member_relations.append(
                    SourceMemberRelation(
                        source_declaration_id=catalog.scope_identities[candidate.statement],
                        kind=accessor.relation_kind,
                        target=SourceResolvedTarget(declaration_id=properties[key].declaration_id),
                    )
                )
        member_relations.extend(self.enums.unresolved_declarations(observation.classes, catalog, context))
        for relation in member_relations:
            if relation.kind is SourceMemberRelationKind.PROPERTY_CANDIDATE:
                catalog.inventory.properties[class_nodes[relation.owner_declaration_id]].append(
                    InventoryLimitation(
                        kind=InventoryLimitationKind.UNSUPPORTED_SYNTAX,
                        location=relation.source_location,
                        description=(
                            f"Declaration {relation.source_declaration_id.qualified_name} "
                            "has unresolved property semantics."
                        ),
                    )
                )
        return PythonSemanticContribution(
            properties={owner: tuple(items.values()) for owner, items in by_class.items()},
            member_relations=tuple(member_relations),
        )

    @singledispatchmethod
    def owner(
        self,
        target: ast.AST,
        candidate: PythonPropertyCandidate,
        catalog: PythonSemanticCatalog,
        context: PythonTypeContext,
    ) -> tuple[SourceResolvedTarget | SourceUnresolvedTarget, SourceMemberKind]:
        return (
            SourceResolvedTarget(declaration_id=catalog.scope_identities[candidate.binding_scope]),
            SourceMemberKind.INSTANCE,
        )

    @owner.register
    def named_owner(
        self,
        target: ast.Name,
        candidate: PythonPropertyCandidate,
        catalog: PythonSemanticCatalog,
        context: PythonTypeContext,
    ) -> tuple[SourceResolvedTarget | SourceUnresolvedTarget, SourceMemberKind]:
        return (
            SourceResolvedTarget(declaration_id=catalog.scope_identities[candidate.binding_scope]),
            self.class_member_kind_dispatch(candidate.statement, context),
        )

    @owner.register
    def attribute_owner(
        self,
        target: ast.Attribute,
        candidate: PythonPropertyCandidate,
        catalog: PythonSemanticCatalog,
        context: PythonTypeContext,
    ) -> tuple[SourceResolvedTarget | SourceUnresolvedTarget, SourceMemberKind]:
        receiver = ast.unparse(target.value)
        owner, scope = catalog.resolve(receiver, candidate.binding_scope)
        if scope in catalog.callable_kinds and receiver == catalog.receiver_name(scope):
            kind = catalog.callable_kinds[scope]
            return (
                owner,
                SourceMemberKind.STATIC if kind is SourceCallableKind.TYPE_METHOD else SourceMemberKind.INSTANCE,
            )
        return owner, SourceMemberKind.STATIC

    @singledispatchmethod
    def class_member_kind(self, statement: ast.stmt, context: PythonTypeContext) -> SourceMemberKind:
        return SourceMemberKind.STATIC

    @class_member_kind.register
    def annotated_member_kind(self, statement: ast.AnnAssign, context: PythonTypeContext) -> SourceMemberKind:
        return (
            SourceMemberKind.STATIC
            if self.types.observe(statement.annotation, context).is_class_variable
            else SourceMemberKind.INSTANCE
        )

    def merge(self, current: SourceClassProperty, incoming: SourceClassProperty) -> SourceClassProperty:
        return SourceClassProperty(
            declaration_id=current.declaration_id,
            owner_declaration_id=current.owner_declaration_id,
            name=current.name,
            is_optional=current.is_optional or incoming.is_optional,
            payload=current.payload,
            type=current.type if current.type.root.form.kind is not SourceTypeKind.ABSENT else incoming.type,
            visibility=current.visibility,
            visibility_origin=current.visibility_origin,
            visibility_convention=current.visibility_convention,
            modifiers=tuple(dict.fromkeys((*current.modifiers, *incoming.modifiers))),
            origins=(*current.origins, *incoming.origins),
            member_kind=current.member_kind,
            assigned_values=(*current.assigned_values, *incoming.assigned_values),
            placement=current.placement,
        )
