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
        if complete and isinstance(candidate.statement, ast.Assign):
            value = candidate.statement.value
            if isinstance(value, ast.Lambda):
                return False
            if isinstance(value, (ast.Constant, ast.Tuple, ast.List, ast.Dict, ast.Set, ast.JoinedStr)):
                return True
            if isinstance(value, ast.Call):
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
            if isinstance(statement, ast.Assign):
                if any(isinstance(target, ast.Name) and target.id == "_ignore_" for target in statement.targets):
                    ignored, known = self.ignored_names(statement.value)
                    complete = complete and known
            elif isinstance(statement, ast.AnnAssign):
                if (
                    isinstance(statement.target, ast.Name)
                    and statement.target.id == "_ignore_"
                    and statement.value is not None
                ):
                    ignored, known = self.ignored_names(statement.value)
                    complete = complete and known
            elif isinstance(
                statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Pass, ast.Import, ast.ImportFrom)
            ):
                continue
            elif not (isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant)):
                complete = False
        return ignored, complete

    @singledispatchmethod
    def ignored_names(self, expression: ast.expr) -> tuple[frozenset[str], bool]:
        return frozenset(), False

    @ignored_names.register
    def ignored_string(self, expression: ast.Constant) -> tuple[frozenset[str], bool]:
        value: object = expression.value
        return (frozenset(value.split()), True) if isinstance(value, str) else (frozenset(), False)

    @ignored_names.register(ast.List)
    @ignored_names.register(ast.Tuple)
    @ignored_names.register(ast.Set)
    def ignored_sequence(self, expression: ast.List | ast.Tuple | ast.Set) -> tuple[frozenset[str], bool]:
        names: set[str] = set()
        for element in expression.elts:
            if not isinstance(element, ast.Constant):
                return frozenset(), False
            value: object = element.value
            if not isinstance(value, str):
                return frozenset(), False
            names.add(value)
        return frozenset(names), True
