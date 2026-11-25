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
from ...observations.property_candidate import PythonPropertyCandidate
from ...observations.source_context import PythonSourceContext
from ...observations.source_observation import PythonSourceObservation
from ..catalog import PythonSemanticCatalog
from ..contribution import PythonSemanticContribution
from ..library_symbol import PythonLibrarySymbol
from ..policies.declaration_identity_factory import PythonDeclarationIdentityFactory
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
        by_class: dict[DeclarationIdentity, dict[tuple[str, SourceMemberKind], SourceClassProperty]] = {}
        member_relations: list[SourceMemberRelation] = []
        active_properties: dict[tuple[ast.AST, str], DeclarationIdentity] = {}
        class_ids = {catalog.scope_identities[item.node] for item in observation.classes}
        for candidate in observation.properties:
            if (
                candidate.target in catalog.scope_identities
                and catalog.scope_identities[candidate.target].family is DeclarationFamily.TYPE
            ):
                continue
            annotation_context = PythonTypeContext(
                context, catalog, candidate.binding_scope, frozenset()
            ).for_declaration(candidate.statement)
            role = self.accessor_symbol(candidate.statement, annotation_context, active_properties)
            binding = (candidate.binding_scope, candidate.name)
            if role is PythonLibrarySymbol.UNRECOGNIZED:
                if binding in active_properties:
                    del active_properties[binding]
                if candidate.statement in catalog.callable_kinds:
                    continue
            owner, kind = self.owner_dispatch(candidate.target, candidate, catalog, annotation_context)
            if owner.kind is SourceBindingKind.UNRESOLVED or owner.declaration_id not in class_ids:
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
            if owner_id not in by_class:
                by_class[owner_id] = {}
            properties = by_class[owner_id]
            key = (candidate.name, kind)
            if role is PythonLibrarySymbol.PROPERTY_SETTER:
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
                active_properties[binding] = catalog.scope_identities[candidate.statement]
                continue
            identity = self.identities.create(
                context, DeclarationFamily.PROPERTY, f"{owner_id.qualified_name}.{candidate.name}", candidate.ordinal
            )
            incoming = self.properties.classify(
                candidate, identity, owner_id, kind, catalog.placement(candidate.binding_scope), annotation_context
            )
            properties[key] = self.merge(properties[key], incoming) if key in properties else incoming
            if role in (PythonLibrarySymbol.BUILTIN_PROPERTY, PythonLibrarySymbol.PROPERTY_GETTER):
                active_properties[binding] = catalog.scope_identities[candidate.statement]
                member_relations.append(
                    SourceMemberRelation(
                        source_declaration_id=catalog.scope_identities[candidate.statement],
                        kind=SourceMemberRelationKind.GETTER_OF,
                        target=SourceResolvedTarget(declaration_id=properties[key].declaration_id),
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
        return self.annotated_scope(statement.annotation, context)

    @singledispatchmethod
    def annotated_scope(self, annotation: ast.expr, context: PythonTypeContext) -> SourceMemberKind:
        symbol = self.types.library_symbol(annotation, context)
        return (
            SourceMemberKind.STATIC
            if symbol in (PythonLibrarySymbol.TYPING_CLASS_VARIABLE, PythonLibrarySymbol.EXTENSIONS_CLASS_VARIABLE)
            else SourceMemberKind.INSTANCE
        )

    @annotated_scope.register
    def subscript_scope(self, annotation: ast.Subscript, context: PythonTypeContext) -> SourceMemberKind:
        return self.annotated_scope(annotation.value, context)

    @singledispatchmethod
    def accessor_symbol(
        self, statement: ast.stmt, context: PythonTypeContext, active: dict[tuple[ast.AST, str], DeclarationIdentity]
    ) -> PythonLibrarySymbol:
        return PythonLibrarySymbol.UNRECOGNIZED

    @accessor_symbol.register(ast.FunctionDef)
    @accessor_symbol.register(ast.AsyncFunctionDef)
    def method_accessor(
        self,
        statement: ast.FunctionDef | ast.AsyncFunctionDef,
        context: PythonTypeContext,
        active: dict[tuple[ast.AST, str], DeclarationIdentity],
    ) -> PythonLibrarySymbol:
        for decorator in statement.decorator_list:
            symbol = self.accessor_decorator(decorator, statement, context, active)
            if symbol in (
                PythonLibrarySymbol.BUILTIN_PROPERTY,
                PythonLibrarySymbol.PROPERTY_GETTER,
                PythonLibrarySymbol.PROPERTY_SETTER,
            ):
                return symbol
        return PythonLibrarySymbol.UNRECOGNIZED

    @singledispatchmethod
    def accessor_decorator(
        self,
        expression: ast.expr,
        statement: ast.FunctionDef | ast.AsyncFunctionDef,
        context: PythonTypeContext,
        active: dict[tuple[ast.AST, str], DeclarationIdentity],
    ) -> PythonLibrarySymbol:
        return self.types.library_symbol(expression, context)

    @accessor_decorator.register
    def member_accessor_decorator(
        self,
        expression: ast.Attribute,
        statement: ast.FunctionDef | ast.AsyncFunctionDef,
        context: PythonTypeContext,
        active: dict[tuple[ast.AST, str], DeclarationIdentity],
    ) -> PythonLibrarySymbol:
        receiver = self.types.reference_form(expression.value)
        binding = (context.binding_scope, statement.name)
        if receiver.kind is SourceTypeKind.NAMED and receiver.name == statement.name and binding in active:
            previous = context.catalog.previous_binding(
                statement.name, context.binding_scope, context.catalog.scope_identities[statement]
            )
            if previous.kind is SourceBindingKind.RESOLVED and previous.declaration_id == active[binding]:
                return context.catalog.library_member(PythonLibrarySymbol.BUILTIN_PROPERTY, expression.attr)
        return self.types.library_symbol(expression, context)

    def merge(self, current: SourceClassProperty, incoming: SourceClassProperty) -> SourceClassProperty:
        return SourceClassProperty(
            declaration_id=current.declaration_id,
            owner_declaration_id=current.owner_declaration_id,
            name=current.name,
            is_optional=current.is_optional or incoming.is_optional,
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
