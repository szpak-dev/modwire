import ast
from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property, singledispatchmethod

from wireup import injectable

from ......shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ......shared.code.models.declarations.source_placement import SourcePlacement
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
        enum_member = self.string_enum_member(candidate.binding_scope, context)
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
    def string_enum_member(self, scope: ast.AST, context: PythonTypeContext) -> bool:
        return False

    @string_enum_member.register
    def string_enum_class_member(self, scope: ast.ClassDef, context: PythonTypeContext) -> bool:
        base_context = PythonTypeContext(
            context.source, context.catalog, context.catalog.binding_scopes[scope], frozenset()
        ).for_declaration(scope)
        return any(
            self.types.library_symbol(base, base_context) is PythonLibrarySymbol.STRING_ENUM for base in scope.bases
        )
