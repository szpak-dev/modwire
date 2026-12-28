import ast
from dataclasses import dataclass
from functools import singledispatchmethod

from wireup import injectable

from ......shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ......shared.code.models.declarations.source_member_relation_kind import SourceMemberRelationKind
from ......shared.code.models.declarations.source_property_candidate_relation import SourcePropertyCandidateRelation
from ......shared.code.models.declarations.source_resolved_target import SourceResolvedTarget
from ......shared.code.models.declarations.source_unresolved_reason import SourceUnresolvedReason
from ......shared.code.models.declarations.source_unresolved_target import SourceUnresolvedTarget
from ......shared.code.models.inventories.inventory_limitation import InventoryLimitation
from ......shared.code.models.inventories.inventory_limitation_kind import InventoryLimitationKind
from ......shared.code.models.inventories.inventory_source_location import InventorySourceLocation
from ......shared.code.models.source_types.enum_member_form import SourceEnumMemberTypeForm
from ......shared.code.models.source_types.kind import SourceTypeKind
from ......shared.code.models.source_types.limitation_kind import SourceTypeLimitationKind
from ......shared.code.models.source_types.named_form import SourceNamedTypeForm
from ......shared.code.models.source_types.node import SourceTypeNode
from ......shared.code.models.source_types.observation import SourceTypeObservation
from ......shared.code.models.values.source_enum_member_property_payload import SourceEnumMemberPropertyPayload
from ......shared.code.models.values.source_member_kind import SourceMemberKind
from ......shared.code.models.values.source_ordinary_property_payload import SourceOrdinaryPropertyPayload
from ......shared.code.models.values.source_property_origin_kind import SourcePropertyOriginKind
from ......shared.code.models.values.source_property_payload_kind import SourcePropertyPayloadKind
from ....models.extractor_invariant_error import ExtractorInvariantError
from ....models.extractor_invariant_violation import ExtractorInvariantViolation
from ...observations.class_candidate import PythonClassCandidate
from ...observations.property_candidate import PythonPropertyCandidate
from ...observations.source_context import PythonSourceContext
from ..catalog import PythonSemanticCatalog
from ..class_member_evidence import PythonClassMemberEvidence
from ..library_symbol import PythonLibrarySymbol
from ..type_context import PythonTypeContext
from .declaration_identity_factory import PythonDeclarationIdentityFactory
from .source_type_reader import PythonSourceTypeReader


@injectable
@dataclass(frozen=True)
class PythonEnumReader:
    types: PythonSourceTypeReader
    identities: PythonDeclarationIdentityFactory

    def index_members(
        self,
        classes: tuple[PythonClassCandidate, ...],
        properties: tuple[PythonPropertyCandidate, ...],
        catalog: PythonSemanticCatalog,
        source: PythonSourceContext,
    ) -> None:
        scopes = {
            candidate.node
            for candidate in classes
            if self.is_enum(candidate.node, PythonTypeContext(source, catalog, candidate.binding_scope, frozenset()))
        }
        if not scopes:
            return
        seen: set[tuple[DeclarationIdentity, str]] = set()
        for candidate in properties:
            if candidate.binding_scope not in scopes:
                continue
            self.index_target(
                candidate.target,
                candidate,
                PythonTypeContext(source, catalog, candidate.binding_scope, frozenset()),
                seen,
            )

    @singledispatchmethod
    def index_target(
        self,
        target: ast.AST,
        candidate: PythonPropertyCandidate,
        context: PythonTypeContext,
        seen: set[tuple[DeclarationIdentity, str]],
    ) -> None:
        return

    @index_target.register
    def index_named_target(
        self,
        target: ast.Name,
        candidate: PythonPropertyCandidate,
        context: PythonTypeContext,
        seen: set[tuple[DeclarationIdentity, str]],
    ) -> None:
        catalog = context.catalog
        if target in catalog.scope_identities:
            return
        owner = catalog.scope_identities[candidate.binding_scope]
        key = (owner, candidate.name)
        if self.enum_member(candidate.binding_scope, candidate, context):
            catalog.enum_member_targets.add(target)
            if key not in seen:
                catalog.enum_members[key] = SourceEnumMemberTypeForm(
                    kind=SourceTypeKind.ENUM_MEMBER,
                    owner_declaration_id=owner,
                    member_declaration_id=self.identities.property_identity(
                        context.source, owner, candidate.name, candidate.ordinal
                    ),
                )
        if key in seen:
            catalog.enum_members.pop(key, None)
        seen.add(key)

    @singledispatchmethod
    def is_enum(self, scope: ast.AST, context: PythonTypeContext) -> bool:
        return False

    @is_enum.register
    def enum_class(self, scope: ast.ClassDef, context: PythonTypeContext) -> bool:
        if scope not in context.catalog.enum_classes:
            base_context = PythonTypeContext(
                context.source, context.catalog, context.catalog.binding_scopes[scope], frozenset()
            ).for_declaration(scope)
            context.catalog.enum_classes[scope] = any(
                self.types.library_symbol(base, base_context)
                in (
                    PythonLibrarySymbol.ENUM,
                    PythonLibrarySymbol.INTEGER_ENUM,
                    PythonLibrarySymbol.STRING_ENUM,
                    PythonLibrarySymbol.FLAG,
                    PythonLibrarySymbol.INTEGER_FLAG,
                )
                for base in scope.bases
            )
        return context.catalog.enum_classes[scope]

    def read_member(
        self,
        candidate: PythonPropertyCandidate,
        ordinary_type: SourceTypeObservation,
        member_kind: SourceMemberKind,
        ordinary_optional: bool,
        context: PythonTypeContext,
    ) -> PythonClassMemberEvidence:
        if candidate.target in context.catalog.enum_member_targets:
            return PythonClassMemberEvidence(
                type=self.owner_type(candidate.binding_scope, context),
                is_optional=False,
                origin_kind=SourcePropertyOriginKind.ENUM_MEMBER,
                member_kind=SourceMemberKind.STATIC,
                payload=SourceEnumMemberPropertyPayload(
                    kind=SourcePropertyPayloadKind.ENUM_MEMBER,
                    backing_type=self.backing_assignment(candidate.statement, context),
                ),
            )
        return PythonClassMemberEvidence(
            type=ordinary_type,
            is_optional=ordinary_optional,
            origin_kind=SourcePropertyOriginKind.FIELD,
            member_kind=member_kind,
            payload=SourceOrdinaryPropertyPayload(kind=SourcePropertyPayloadKind.ORDINARY),
        )

    @singledispatchmethod
    def owner_type(self, scope: ast.AST, context: PythonTypeContext) -> SourceTypeObservation:
        raise ExtractorInvariantError(
            ExtractorInvariantViolation.UNCLASSIFIED_CLASS, "Enum member requires class owner"
        )

    @owner_type.register
    def class_owner_type(self, scope: ast.ClassDef, context: PythonTypeContext) -> SourceTypeObservation:
        return self.named_type(scope.name, SourceResolvedTarget(declaration_id=context.catalog.scope_identities[scope]))

    def literal_type(self, name: str) -> SourceTypeObservation:
        return self.named_type(name, SourceUnresolvedTarget(reason=SourceUnresolvedReason.UNOBSERVED))

    def named_type(self, name: str, target: SourceResolvedTarget | SourceUnresolvedTarget) -> SourceTypeObservation:
        return SourceTypeObservation(
            root=SourceTypeNode(
                form=SourceNamedTypeForm(kind=SourceTypeKind.NAMED, name=name, target=target), children=()
            ),
            limitations=(),
        )

    @singledispatchmethod
    def backing_assignment(self, statement: ast.stmt, context: PythonTypeContext) -> SourceTypeObservation:
        raise ExtractorInvariantError(
            ExtractorInvariantViolation.UNSUPPORTED_VALUE_STATEMENT, "Enum member requires an assignment"
        )

    @backing_assignment.register
    def assigned_backing(self, statement: ast.Assign, context: PythonTypeContext) -> SourceTypeObservation:
        return self.backing_expression(statement.value, context)

    @backing_assignment.register
    def annotated_backing(self, statement: ast.AnnAssign, context: PythonTypeContext) -> SourceTypeObservation:
        if statement.value is None:
            raise ExtractorInvariantError(
                ExtractorInvariantViolation.UNSUPPORTED_VALUE_STATEMENT, "Enum member requires an assigned value"
            )
        return self.backing_expression(statement.value, context)

    @singledispatchmethod
    def backing_expression(self, expression: ast.expr, context: PythonTypeContext) -> SourceTypeObservation:
        return self.types.unsupported(
            expression, context, True, context.source.content, SourceTypeLimitationKind.UNSUPPORTED_SYNTAX
        ).type

    @backing_expression.register
    def constant_backing(self, expression: ast.Constant, context: PythonTypeContext) -> SourceTypeObservation:
        value: object = expression.value
        return self.constant_type(value, expression, context)

    @singledispatchmethod
    def constant_type(
        self, value: object, expression: ast.Constant, context: PythonTypeContext
    ) -> SourceTypeObservation:
        return self.types.unsupported(
            expression, context, True, context.source.content, SourceTypeLimitationKind.UNSUPPORTED_SYNTAX
        ).type

    @constant_type.register
    def str_backing(self, value: str, expression: ast.Constant, context: PythonTypeContext) -> SourceTypeObservation:
        return self.literal_type("str")

    @constant_type.register
    def int_backing(self, value: int, expression: ast.Constant, context: PythonTypeContext) -> SourceTypeObservation:
        return self.literal_type("int")

    @constant_type.register
    def bool_backing(self, value: bool, expression: ast.Constant, context: PythonTypeContext) -> SourceTypeObservation:
        return self.literal_type("bool")

    @constant_type.register
    def float_backing(
        self, value: float, expression: ast.Constant, context: PythonTypeContext
    ) -> SourceTypeObservation:
        return self.literal_type("float")

    @constant_type.register
    def bytes_backing(
        self, value: bytes, expression: ast.Constant, context: PythonTypeContext
    ) -> SourceTypeObservation:
        return self.literal_type("bytes")

    @constant_type.register
    def complex_backing(
        self, value: complex, expression: ast.Constant, context: PythonTypeContext
    ) -> SourceTypeObservation:
        return self.literal_type("complex")

    @constant_type.register
    def none_backing(self, value: None, expression: ast.Constant, context: PythonTypeContext) -> SourceTypeObservation:
        return self.literal_type("None")

    @singledispatchmethod
    def enum_member(self, scope: ast.AST, candidate: PythonPropertyCandidate, context: PythonTypeContext) -> bool:
        return False

    @enum_member.register
    def enum_class_member(
        self, scope: ast.ClassDef, candidate: PythonPropertyCandidate, context: PythonTypeContext
    ) -> bool:
        if not self.is_enum(scope, context):
            return False
        if self.excluded_member(scope, candidate.name, context):
            return False
        _, complete = context.catalog.enum_exclusions[scope]
        if not complete:
            return self.unresolved_enum_member(scope, candidate, context)
        return self.enum_assignment(candidate.statement, scope, candidate, context)

    def excluded_member(self, scope: ast.ClassDef, name: str, context: PythonTypeContext) -> bool:
        private = name.startswith("__") and not name.endswith("__")
        dunder = len(name) > 4 and name.startswith("__") and name.endswith("__") and name[2] != "_" and name[-3] != "_"
        sunder = len(name) > 2 and name.startswith("_") and name.endswith("_") and name[1] != "_" and name[-2] != "_"
        if private or dunder or sunder:
            return True
        if scope not in context.catalog.enum_exclusions:
            context.catalog.enum_exclusions[scope] = self.enum_exclusions(scope)
        ignored, complete = context.catalog.enum_exclusions[scope]
        return complete and name in ignored

    def unresolved_declarations(
        self,
        classes: tuple[PythonClassCandidate, ...],
        catalog: PythonSemanticCatalog,
        context: PythonSourceContext,
    ) -> tuple[SourcePropertyCandidateRelation, ...]:
        candidates: list[SourcePropertyCandidateRelation] = []
        for candidate in classes:
            if candidate.binding_scope not in catalog.inventory.properties:
                continue
            type_context = PythonTypeContext(context, catalog, candidate.binding_scope, frozenset()).for_declaration(
                candidate.node
            )
            candidates.extend(self.unresolved_declaration(candidate.binding_scope, candidate, type_context))
        return tuple(candidates)

    @singledispatchmethod
    def unresolved_declaration(
        self, scope: ast.AST, candidate: PythonClassCandidate, context: PythonTypeContext
    ) -> tuple[SourcePropertyCandidateRelation, ...]:
        return ()

    @unresolved_declaration.register
    def nested_enum_declaration(
        self, scope: ast.ClassDef, candidate: PythonClassCandidate, context: PythonTypeContext
    ) -> tuple[SourcePropertyCandidateRelation, ...]:
        if not self.is_enum(scope, context) or self.excluded_member(scope, candidate.node.name, context):
            return ()
        decorators = candidate.node.decorator_list
        if (
            len(decorators) == 1
            and self.types.library_symbol(decorators[0], context) is PythonLibrarySymbol.ENUM_NONMEMBER
        ):
            return ()
        return (
            SourcePropertyCandidateRelation(
                kind=SourceMemberRelationKind.PROPERTY_CANDIDATE,
                source_declaration_id=context.catalog.scope_identities[candidate.node],
                owner_declaration_id=context.catalog.scope_identities[scope],
                source_location=InventorySourceLocation(
                    start_line=candidate.source_span[0], end_line=candidate.source_span[1]
                ),
                reason=SourceUnresolvedReason.UNOBSERVED,
            ),
        )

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

    @enum_assignment.register
    def annotated_enum_member(
        self,
        statement: ast.AnnAssign,
        scope: ast.ClassDef,
        candidate: PythonPropertyCandidate,
        context: PythonTypeContext,
    ) -> bool:
        return statement.value is not None and self.enum_value(statement.value, scope, candidate, context)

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
