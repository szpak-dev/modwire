import ast
from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property, singledispatchmethod

from wireup import injectable

from ......shared.code.models.declarations.declaration_family import DeclarationFamily
from ......shared.code.models.declarations.source_alias_declaration_payload import SourceAliasDeclarationPayload
from ......shared.code.models.declarations.source_conventional_visibility import SourceConventionalVisibility
from ......shared.code.models.declarations.source_declaration import SourceDeclaration
from ......shared.code.models.declarations.source_declaration_payload_kind import SourceDeclarationPayloadKind
from ......shared.code.models.declarations.source_modifier_kind import SourceModifierKind
from ......shared.code.models.declarations.source_symbol_kind import SourceSymbolKind
from ......shared.code.models.declarations.source_visibility import SourceVisibility
from ......shared.code.models.declarations.source_visibility_convention_kind import SourceVisibilityConventionKind
from ......shared.code.models.declarations.source_visibility_origin import SourceVisibilityOrigin
from ......shared.code.models.inventories.inventory_coverage import InventoryCoverage
from ......shared.code.models.inventories.inventory_status import InventoryStatus
from ......shared.code.models.inventories.member_inventory_coverage import MemberInventoryCoverage
from ......shared.code.models.values.source_value import SourceValue
from ......shared.code.models.values.source_value_declaration_kind import SourceValueDeclarationKind
from ......shared.code.models.values.source_value_scope import SourceValueScope
from ...observations.source_context import PythonSourceContext
from ...observations.source_observation import PythonSourceObservation
from ...observations.value_candidate import PythonValueCandidate
from ..catalog import PythonSemanticCatalog
from ..contribution import PythonSemanticContribution
from ..library_symbol import PythonLibrarySymbol
from ..policies.source_type_reader import PythonSourceTypeReader
from ..policies.visibility_policy import PythonVisibilityPolicy
from ..reader import PythonSemanticContributor
from ..type_context import PythonTypeContext


@injectable(as_type=PythonSemanticContributor, qualifier="50-value")
@dataclass(frozen=True)
class ValueSemanticContributor(PythonSemanticContributor):
    visibility: PythonVisibilityPolicy
    types: PythonSourceTypeReader

    @cached_property
    def has_final_annotation_dispatch(self) -> Callable[[ast.stmt, PythonTypeContext], bool]:
        return self.has_final_annotation

    @cached_property
    def value_kind_dispatch(self) -> Callable[[ast.stmt], SourceSymbolKind]:
        return self.value_kind

    @cached_property
    def expression_kind_dispatch(self) -> Callable[[ast.expr], SourceSymbolKind]:
        return self.expression_kind

    @cached_property
    def value_scope_dispatch(self) -> Callable[[ast.AST], SourceValueScope]:
        return self.value_scope

    @property
    def order(self) -> int:
        return 50

    def contribute(
        self,
        observation: PythonSourceObservation,
        catalog: PythonSemanticCatalog,
        context: PythonSourceContext,
    ) -> PythonSemanticContribution:
        values: list[SourceValue] = []
        aliases: list[SourceDeclaration] = []
        for candidate in observation.values:
            if candidate.target not in catalog.scope_identities:
                continue
            if catalog.scope_identities[candidate.target].family is DeclarationFamily.TYPE:
                aliases.append(self.source_alias(candidate, catalog, context))
            else:
                values.append(self.source_value(candidate, catalog, context))
        return PythonSemanticContribution(values=tuple(values), declarations=tuple(aliases))

    def source_alias(
        self, candidate: PythonValueCandidate, catalog: PythonSemanticCatalog, context: PythonSourceContext
    ) -> SourceDeclaration:
        annotation_context = PythonTypeContext(context, catalog, candidate.binding_scope, frozenset()).for_declaration(
            candidate.statement
        )
        start, end = candidate.source_span
        absent = InventoryCoverage(status=InventoryStatus.NOT_APPLICABLE, limitations=())
        return SourceDeclaration(
            declaration_id=catalog.scope_identities[candidate.target],
            kind=SourceSymbolKind.TYPE_ALIAS,
            name=candidate.target.id,
            visibility=SourceVisibility.PUBLIC,
            visibility_origin=SourceVisibilityOrigin.LANGUAGE_DEFAULT,
            visibility_convention=SourceConventionalVisibility(
                kind=SourceVisibilityConventionKind.NAMING, value=self.visibility.classify(candidate.target.id)
            ),
            modifiers=(),
            type_parameters=self.types.type_parameters(
                annotation_context.declared_parameters(candidate.statement), annotation_context
            ),
            payload=SourceAliasDeclarationPayload(
                kind=SourceDeclarationPayloadKind.ALIAS,
                target=self.types.read(candidate.statement.value, annotation_context),
            ),
            declaration_annotations=(),
            line_count=end - start + 1,
            placement=catalog.placement(candidate.binding_scope),
            inventory=MemberInventoryCoverage(
                methods=absent, abstract_methods=absent, properties=absent, signatures=absent
            ),
        )

    def source_value(
        self,
        candidate: PythonValueCandidate,
        catalog: PythonSemanticCatalog,
        context: PythonSourceContext,
    ) -> SourceValue:
        annotation_context = PythonTypeContext(context, catalog, candidate.binding_scope, frozenset())
        start, end = candidate.source_span
        return SourceValue(
            declaration_id=catalog.scope_identities[candidate.target],
            name=candidate.target.id,
            visibility=SourceVisibility.PUBLIC,
            visibility_origin=SourceVisibilityOrigin.LANGUAGE_DEFAULT,
            visibility_convention=SourceConventionalVisibility(
                kind=SourceVisibilityConventionKind.NAMING, value=self.visibility.classify(candidate.target.id)
            ),
            modifiers=(SourceModifierKind.FINAL,)
            if self.has_final_annotation_dispatch(candidate.statement, annotation_context)
            else (),
            line_count=end - start + 1,
            declaration_kind=(
                SourceValueDeclarationKind.CONSTANT
                if self.is_constant(candidate, annotation_context)
                else SourceValueDeclarationKind.ASSIGNMENT
            ),
            value_kind=self.value_kind_dispatch(candidate.statement),
            scope=self.value_scope_dispatch(candidate.binding_scope),
            placement=catalog.placement(candidate.binding_scope),
        )

    def is_constant(self, candidate: PythonValueCandidate, context: PythonTypeContext) -> bool:
        return candidate.target.id.isupper() or self.has_final_annotation_dispatch(candidate.statement, context)

    @singledispatchmethod
    def has_final_annotation(self, statement: ast.stmt, context: PythonTypeContext) -> bool:
        return False

    @has_final_annotation.register
    def annotated_has_final_annotation(self, statement: ast.AnnAssign, context: PythonTypeContext) -> bool:
        annotation = statement.annotation
        if isinstance(annotation, ast.Subscript):
            annotation = annotation.value
        return self.types.library_symbol(annotation, context) in (
            PythonLibrarySymbol.TYPING_FINAL,
            PythonLibrarySymbol.EXTENSIONS_FINAL,
        )

    @singledispatchmethod
    def value_kind(self, statement: ast.stmt) -> SourceSymbolKind:
        return SourceSymbolKind.VALUE_UNKNOWN

    @value_kind.register
    def assigned_value_kind(self, statement: ast.Assign) -> SourceSymbolKind:
        return self.expression_kind_dispatch(statement.value)

    @value_kind.register
    def annotated_value_kind(self, statement: ast.AnnAssign) -> SourceSymbolKind:
        if statement.value is None:
            return SourceSymbolKind.VALUE_UNKNOWN
        return self.expression_kind_dispatch(statement.value)

    @singledispatchmethod
    def expression_kind(self, expression: ast.expr) -> SourceSymbolKind:
        return SourceSymbolKind.VALUE_UNKNOWN

    @expression_kind.register
    def lambda_expression_kind(self, expression: ast.Lambda) -> SourceSymbolKind:
        return SourceSymbolKind.VALUE_CALLABLE

    @expression_kind.register
    def constant_expression_kind(self, expression: ast.Constant) -> SourceSymbolKind:
        return SourceSymbolKind.VALUE_LITERAL

    @expression_kind.register
    def list_expression_kind(self, expression: ast.List) -> SourceSymbolKind:
        return SourceSymbolKind.VALUE_OBJECT

    @expression_kind.register
    def tuple_expression_kind(self, expression: ast.Tuple) -> SourceSymbolKind:
        return SourceSymbolKind.VALUE_OBJECT

    @expression_kind.register
    def set_expression_kind(self, expression: ast.Set) -> SourceSymbolKind:
        return SourceSymbolKind.VALUE_OBJECT

    @expression_kind.register
    def dict_expression_kind(self, expression: ast.Dict) -> SourceSymbolKind:
        return SourceSymbolKind.VALUE_OBJECT

    @expression_kind.register
    def call_expression_kind(self, expression: ast.Call) -> SourceSymbolKind:
        return SourceSymbolKind.VALUE_OBJECT

    @singledispatchmethod
    def value_scope(self, scope: ast.AST) -> SourceValueScope:
        return SourceValueScope.LOCAL

    @value_scope.register
    def module_value_scope(self, scope: ast.Module) -> SourceValueScope:
        return SourceValueScope.MODULE
