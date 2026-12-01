import ast
from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property, singledispatchmethod

from wireup import injectable

from ......shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ......shared.code.models.declarations.source_placement import SourcePlacement
from ......shared.code.models.inventories.inventory_limitation import InventoryLimitation
from ......shared.code.models.inventories.inventory_limitation_kind import InventoryLimitationKind
from ......shared.code.models.inventories.inventory_source_location import InventorySourceLocation
from ......shared.code.models.source_types.kind import SourceTypeKind
from ......shared.code.models.source_types.named_form import SourceNamedTypeForm
from ......shared.code.models.source_types.node import SourceTypeNode
from ......shared.code.models.source_types.observation import SourceTypeObservation
from ......shared.code.models.values.source_class_property import SourceClassProperty
from ......shared.code.models.values.source_member_kind import SourceMemberKind
from ......shared.code.models.values.source_property_origin_kind import SourcePropertyOriginKind
from ....models.extractor_invariant_error import ExtractorInvariantError
from ....models.extractor_invariant_violation import ExtractorInvariantViolation
from ...observations.property_candidate import PythonPropertyCandidate
from ..library_symbol import PythonLibrarySymbol
from ..policies.assigned_value_reader import PythonAssignedValueReader
from ..policies.source_type_reader import PythonSourceTypeReader
from ..policies.visibility_policy import PythonVisibilityPolicy
from ..type_context import PythonTypeContext
from .classifier import PythonPropertyRule


@injectable(as_type=PythonPropertyRule, qualifier="20-assigned-class")
@dataclass(frozen=True)
class AssignedClassPropertyRule(PythonPropertyRule):
    assigned_values: PythonAssignedValueReader
    visibility: PythonVisibilityPolicy
    types: PythonSourceTypeReader

    @cached_property
    def is_assignment_dispatch(self) -> Callable[[ast.stmt], bool]:
        return self.is_assignment

    @cached_property
    def read_dispatch(
        self,
    ) -> Callable[
        [
            ast.stmt,
            PythonPropertyCandidate,
            DeclarationIdentity,
            DeclarationIdentity,
            SourceMemberKind,
            SourcePlacement,
            PythonTypeContext,
        ],
        SourceClassProperty,
    ]:
        return self.read

    @property
    def order(self) -> int:
        return 20

    def applies(self, candidate: PythonPropertyCandidate) -> bool:
        return self.is_class_target_dispatch(candidate.target) and self.is_assignment_dispatch(candidate.statement)

    def classify(
        self,
        candidate: PythonPropertyCandidate,
        declaration_id: DeclarationIdentity,
        owner_declaration_id: DeclarationIdentity,
        member_kind: SourceMemberKind,
        placement: SourcePlacement,
        context: PythonTypeContext,
    ) -> SourceClassProperty:
        return self.read_dispatch(
            candidate.statement, candidate, declaration_id, owner_declaration_id, member_kind, placement, context
        )

    @singledispatchmethod
    def is_assignment(self, statement: ast.stmt) -> bool:
        return False

    @is_assignment.register
    def assignment_is_assignment(self, statement: ast.Assign) -> bool:
        return True

    @singledispatchmethod
    def read(
        self,
        statement: ast.stmt,
        candidate: PythonPropertyCandidate,
        declaration_id: DeclarationIdentity,
        owner_declaration_id: DeclarationIdentity,
        member_kind: SourceMemberKind,
        placement: SourcePlacement,
        context: PythonTypeContext,
    ) -> SourceClassProperty:
        raise ExtractorInvariantError(
            ExtractorInvariantViolation.ASSIGNED_CLASS_PROPERTY_REQUIRES_ASSIGNMENT, candidate.name
        )

    @read.register
    def read_assignment(
        self,
        statement: ast.Assign,
        candidate: PythonPropertyCandidate,
        declaration_id: DeclarationIdentity,
        owner_declaration_id: DeclarationIdentity,
        member_kind: SourceMemberKind,
        placement: SourcePlacement,
        context: PythonTypeContext,
    ) -> SourceClassProperty:
        enum_member = self.string_enum_member(candidate.binding_scope, candidate, context)
        return self.build(
            candidate=candidate,
            declaration_id=declaration_id,
            owner_declaration_id=owner_declaration_id,
            is_optional=self.value_is_none_dispatch(statement.value),
            type=SourceTypeObservation(
                root=SourceTypeNode(form=SourceNamedTypeForm(kind=SourceTypeKind.NAMED, name="str"), children=()),
                limitations=(),
            )
            if enum_member
            else self.types.read(None, context),
            visibility=self.visibility.classify(candidate.name),
            member_kind=member_kind,
            placement=placement,
            origin_kind=SourcePropertyOriginKind.ENUM_MEMBER if enum_member else SourcePropertyOriginKind.FIELD,
            modifiers=self.source_modifiers(candidate.statement, context),
            assigned_value=self.assigned_values.read_expression(statement.value),
        )

    @singledispatchmethod
    def string_enum_member(
        self, scope: ast.AST, candidate: PythonPropertyCandidate, context: PythonTypeContext
    ) -> bool:
        return False

    @string_enum_member.register
    def string_enum_class_member(
        self, scope: ast.ClassDef, candidate: PythonPropertyCandidate, context: PythonTypeContext
    ) -> bool:
        base_context = PythonTypeContext(
            context.source, context.catalog, context.catalog.binding_scopes[scope], frozenset()
        ).for_declaration(scope)
        if not any(
            self.types.library_symbol(base, base_context) is PythonLibrarySymbol.STRING_ENUM for base in scope.bases
        ):
            return False
        name = candidate.name
        private = name.startswith("__") and not name.endswith("__")
        dunder = len(name) > 4 and name.startswith("__") and name.endswith("__") and name[2] != "_" and name[-3] != "_"
        sunder = len(name) > 2 and name.startswith("_") and name.endswith("_") and name[1] != "_" and name[-2] != "_"
        if private or dunder or sunder:
            return False
        if scope not in context.catalog.enum_exclusions:
            context.catalog.enum_exclusions[scope] = self.enum_exclusions(scope)
        ignored, complete = context.catalog.enum_exclusions[scope]
        if name in ignored:
            return False
        if not complete:
            return self.unresolved_enum_member(scope, candidate, context)
        return self.enum_assignment(candidate.statement, scope, candidate, context)

    @singledispatchmethod
    def enum_assignment(
        self, statement: ast.stmt, scope: ast.ClassDef, candidate: PythonPropertyCandidate, context: PythonTypeContext
    ) -> bool:
        return self.unresolved_enum_member(scope, candidate, context)

    @enum_assignment.register
    def assigned_enum_member(
        self, statement: ast.Assign, scope: ast.ClassDef, candidate: PythonPropertyCandidate, context: PythonTypeContext
    ) -> bool:
        return self.enum_value(statement.value, scope, candidate, context)

    @singledispatchmethod
    def enum_value(
        self, value: ast.expr, scope: ast.ClassDef, candidate: PythonPropertyCandidate, context: PythonTypeContext
    ) -> bool:
        return self.unresolved_enum_member(scope, candidate, context)

    @enum_value.register
    def lambda_enum_value(
        self, value: ast.Lambda, scope: ast.ClassDef, candidate: PythonPropertyCandidate, context: PythonTypeContext
    ) -> bool:
        return False

    @enum_value.register(ast.Constant)
    @enum_value.register(ast.Tuple)
    @enum_value.register(ast.List)
    @enum_value.register(ast.Dict)
    @enum_value.register(ast.Set)
    @enum_value.register(ast.JoinedStr)
    def literal_enum_value(
        self,
        value: ast.Constant | ast.Tuple | ast.List | ast.Dict | ast.Set | ast.JoinedStr,
        scope: ast.ClassDef,
        candidate: PythonPropertyCandidate,
        context: PythonTypeContext,
    ) -> bool:
        return True

    @enum_value.register
    def called_enum_value(
        self, value: ast.Call, scope: ast.ClassDef, candidate: PythonPropertyCandidate, context: PythonTypeContext
    ) -> bool:
        symbol = self.types.library_symbol(value.func, context)
        if symbol in (PythonLibrarySymbol.ENUM_AUTO, PythonLibrarySymbol.ENUM_MEMBER):
            return True
        if symbol in (
            PythonLibrarySymbol.ENUM_NONMEMBER,
            PythonLibrarySymbol.BUILTIN_PROPERTY,
            PythonLibrarySymbol.BUILTIN_STATIC_METHOD,
            PythonLibrarySymbol.BUILTIN_CLASS_METHOD,
        ):
            return False
        return self.unresolved_enum_member(scope, candidate, context)

    def unresolved_enum_member(
        self, scope: ast.ClassDef, candidate: PythonPropertyCandidate, context: PythonTypeContext
    ) -> bool:
        if scope not in context.catalog.inventory.properties:
            context.catalog.inventory.properties[scope] = []
        context.catalog.inventory.properties[scope].append(
            InventoryLimitation(
                kind=InventoryLimitationKind.DYNAMIC_STRUCTURE,
                location=InventorySourceLocation(
                    start_line=candidate.source_span[0], end_line=candidate.source_span[1]
                ),
                description=f"Enum membership for {candidate.name} depends on runtime namespace or value behavior.",
            )
        )
        return False

    def enum_exclusions(self, scope: ast.ClassDef) -> tuple[frozenset[str], bool]:
        ignored: frozenset[str] = frozenset()
        complete = True
        for statement in scope.body:
            ignored, complete = self.enum_exclusion(statement, ignored, complete)
        return ignored, complete

    @singledispatchmethod
    def enum_exclusion(
        self, statement: ast.stmt, ignored: frozenset[str], complete: bool
    ) -> tuple[frozenset[str], bool]:
        return ignored, False

    @enum_exclusion.register
    def assigned_exclusion(
        self, statement: ast.Assign, ignored: frozenset[str], complete: bool
    ) -> tuple[frozenset[str], bool]:
        if any(self.is_ignore_target(target) for target in statement.targets):
            ignored, known = self.ignored_names(statement.value)
            return ignored, complete and known
        return ignored, complete

    @enum_exclusion.register
    def annotated_exclusion(
        self, statement: ast.AnnAssign, ignored: frozenset[str], complete: bool
    ) -> tuple[frozenset[str], bool]:
        if self.is_ignore_target(statement.target) and statement.value is not None:
            ignored, known = self.ignored_names(statement.value)
            return ignored, complete and known
        return ignored, complete

    @enum_exclusion.register(ast.FunctionDef)
    @enum_exclusion.register(ast.AsyncFunctionDef)
    @enum_exclusion.register(ast.ClassDef)
    @enum_exclusion.register(ast.Pass)
    @enum_exclusion.register(ast.Import)
    @enum_exclusion.register(ast.ImportFrom)
    def declared_exclusion(
        self,
        statement: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef | ast.Pass | ast.Import | ast.ImportFrom,
        ignored: frozenset[str],
        complete: bool,
    ) -> tuple[frozenset[str], bool]:
        return ignored, complete

    @enum_exclusion.register
    def expression_exclusion(
        self, statement: ast.Expr, ignored: frozenset[str], complete: bool
    ) -> tuple[frozenset[str], bool]:
        return ignored, complete and self.namespace_literal(statement.value)

    @singledispatchmethod
    def is_ignore_target(self, target: ast.expr) -> bool:
        return False

    @is_ignore_target.register
    def named_ignore_target(self, target: ast.Name) -> bool:
        return target.id == "_ignore_"

    @singledispatchmethod
    def namespace_literal(self, expression: ast.expr) -> bool:
        return False

    @namespace_literal.register
    def constant_namespace_literal(self, expression: ast.Constant) -> bool:
        return True

    @singledispatchmethod
    def ignored_names(self, expression: ast.expr) -> tuple[frozenset[str], bool]:
        return frozenset(), False

    @ignored_names.register
    def ignored_string(self, expression: ast.Constant) -> tuple[frozenset[str], bool]:
        return self.ignored_constant_value(expression.value, True)

    @singledispatchmethod
    def ignored_constant_value(self, value: object, split: bool) -> tuple[frozenset[str], bool]:
        return frozenset(), False

    @ignored_constant_value.register
    def ignored_string_value(self, value: str, split: bool) -> tuple[frozenset[str], bool]:
        return frozenset(value.split()) if split else frozenset((value,)), True

    @singledispatchmethod
    def ignored_sequence_item(self, expression: ast.expr) -> tuple[frozenset[str], bool]:
        return frozenset(), False

    @ignored_sequence_item.register
    def ignored_constant_item(self, expression: ast.Constant) -> tuple[frozenset[str], bool]:
        return self.ignored_constant_value(expression.value, False)

    @ignored_names.register(ast.List)
    @ignored_names.register(ast.Tuple)
    @ignored_names.register(ast.Set)
    def ignored_sequence(self, expression: ast.List | ast.Tuple | ast.Set) -> tuple[frozenset[str], bool]:
        names: set[str] = set()
        for element in expression.elts:
            values, known = self.ignored_sequence_item(element)
            if not known:
                return frozenset(), False
            names.update(values)
        return frozenset(names), True
