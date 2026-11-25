import ast
from abc import ABC, abstractmethod
from collections.abc import Callable, Hashable, Mapping
from dataclasses import dataclass
from functools import cached_property, singledispatchmethod

from wireup import injectable

from ......shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ......shared.code.models.declarations.source_conventional_visibility import SourceConventionalVisibility
from ......shared.code.models.declarations.source_modifier_kind import SourceModifierKind
from ......shared.code.models.declarations.source_placement import SourcePlacement
from ......shared.code.models.declarations.source_visibility import SourceVisibility
from ......shared.code.models.declarations.source_visibility_convention_kind import SourceVisibilityConventionKind
from ......shared.code.models.declarations.source_visibility_origin import SourceVisibilityOrigin
from ......shared.code.models.source_types.observation import SourceTypeObservation
from ......shared.code.models.values.source_assigned_value import SourceAssignedValue
from ......shared.code.models.values.source_class_property import SourceClassProperty
from ......shared.code.models.values.source_member_kind import SourceMemberKind
from ......shared.code.models.values.source_property_origin import SourcePropertyOrigin
from ......shared.code.models.values.source_property_origin_kind import SourcePropertyOriginKind
from ....models.extractor_invariant_error import ExtractorInvariantError
from ....models.extractor_invariant_violation import ExtractorInvariantViolation
from ...observations.property_candidate import PythonPropertyCandidate
from ..library_symbol import PythonLibrarySymbol
from ..policies.source_type_reader import PythonSourceTypeReader
from ..type_context import PythonTypeContext


class PythonPropertyRule(ABC):
    types: PythonSourceTypeReader

    @cached_property
    def is_class_target_dispatch(self) -> Callable[[ast.AST], bool]:
        return self.is_class_target

    @cached_property
    def annotation_is_optional_dispatch(self) -> Callable[[ast.expr, PythonTypeContext], bool]:
        return self.annotation_is_optional

    @cached_property
    def annotated_type_is_optional_dispatch(self) -> Callable[[ast.expr, PythonTypeContext], bool]:
        return self.annotated_type_is_optional

    @cached_property
    def is_union_dispatch(self) -> Callable[[ast.operator], bool]:
        return self.is_union

    @cached_property
    def value_is_none_dispatch(self) -> Callable[[ast.expr], bool]:
        return self.value_is_none

    @cached_property
    def expression_name_dispatch(self) -> Callable[[ast.expr], str]:
        return self.expression_name

    @cached_property
    def optional_parameters_dispatch(self) -> Callable[[ast.AST, PythonTypeContext], set[str]]:
        return self.optional_parameters

    @property
    @abstractmethod
    def order(self) -> int:
        raise NotImplementedError

    @abstractmethod
    def applies(self, candidate: PythonPropertyCandidate) -> bool:
        raise NotImplementedError

    @abstractmethod
    def classify(
        self,
        candidate: PythonPropertyCandidate,
        declaration_id: DeclarationIdentity,
        owner_declaration_id: DeclarationIdentity,
        member_kind: SourceMemberKind,
        placement: SourcePlacement,
        context: PythonTypeContext,
    ) -> SourceClassProperty:
        raise NotImplementedError

    def build(
        self,
        candidate: PythonPropertyCandidate,
        declaration_id: DeclarationIdentity,
        owner_declaration_id: DeclarationIdentity,
        member_kind: SourceMemberKind,
        placement: SourcePlacement,
        is_optional: bool,
        type: SourceTypeObservation,
        visibility: SourceVisibility,
        assigned_value: SourceAssignedValue,
        origin_kind: SourcePropertyOriginKind,
        modifiers: tuple[SourceModifierKind, ...],
    ) -> SourceClassProperty:
        return SourceClassProperty(
            declaration_id=declaration_id,
            owner_declaration_id=owner_declaration_id,
            name=candidate.name,
            is_optional=is_optional,
            type=type,
            visibility=SourceVisibility.PUBLIC,
            visibility_origin=SourceVisibilityOrigin.LANGUAGE_DEFAULT,
            visibility_convention=SourceConventionalVisibility(
                kind=SourceVisibilityConventionKind.NAMING, value=visibility
            ),
            modifiers=modifiers,
            origins=(
                SourcePropertyOrigin(
                    kind=origin_kind,
                    placement=placement,
                    line_start=candidate.source_span[0],
                    line_end=candidate.source_span[1],
                ),
            ),
            member_kind=member_kind,
            placement=placement,
            assigned_values=(assigned_value,),
        )

    @singledispatchmethod
    def is_class_target(self, target: ast.AST) -> bool:
        return False

    @is_class_target.register
    def class_target(self, target: ast.Name) -> bool:
        return True

    @singledispatchmethod
    def annotation_is_optional(self, node: ast.expr, context: PythonTypeContext) -> bool:
        return False

    @annotation_is_optional.register
    def constant_annotation_is_optional(self, node: ast.Constant, context: PythonTypeContext) -> bool:
        return node.value is None

    @annotation_is_optional.register
    def name_annotation_is_optional(self, node: ast.Name, context: PythonTypeContext) -> bool:
        return False

    @annotation_is_optional.register
    def attribute_annotation_is_optional(self, node: ast.Attribute, context: PythonTypeContext) -> bool:
        return False

    @annotation_is_optional.register
    def subscript_annotation_is_optional(self, node: ast.Subscript, context: PythonTypeContext) -> bool:
        constructor = self.types.library_symbol(node.value, context)
        if constructor is PythonLibrarySymbol.TYPING_OPTIONAL:
            return True
        if constructor is PythonLibrarySymbol.TYPING_UNION:
            return self.annotation_is_optional_dispatch(node.slice, context)
        if constructor in (PythonLibrarySymbol.TYPING_ANNOTATED, PythonLibrarySymbol.EXTENSIONS_ANNOTATED):
            return self.annotated_type_is_optional_dispatch(node.slice, context)
        return False

    @annotation_is_optional.register
    def union_annotation_is_optional(self, node: ast.BinOp, context: PythonTypeContext) -> bool:
        return self.is_union_dispatch(node.op) and (
            self.annotation_is_optional_dispatch(node.left, context)
            or self.annotation_is_optional_dispatch(node.right, context)
        )

    @annotation_is_optional.register
    def tuple_annotation_is_optional(self, node: ast.Tuple, context: PythonTypeContext) -> bool:
        return any(self.annotation_is_optional_dispatch(item, context) for item in node.elts)

    @singledispatchmethod
    def annotated_type_is_optional(self, node: ast.expr, context: PythonTypeContext) -> bool:
        return self.annotation_is_optional_dispatch(node, context)

    @annotated_type_is_optional.register
    def annotated_arguments_type_is_optional(self, node: ast.Tuple, context: PythonTypeContext) -> bool:
        return bool(node.elts) and self.annotation_is_optional_dispatch(node.elts[0], context)

    @singledispatchmethod
    def is_union(self, operator: ast.operator) -> bool:
        return False

    @is_union.register
    def bit_or_is_union(self, operator: ast.BitOr) -> bool:
        return True

    @singledispatchmethod
    def value_is_none(self, node: ast.expr) -> bool:
        return False

    @value_is_none.register
    def constant_value_is_none(self, node: ast.Constant) -> bool:
        return node.value is None

    @singledispatchmethod
    def expression_name(self, node: ast.expr) -> str:
        return ""

    @expression_name.register
    def named_expression_name(self, node: ast.Name) -> str:
        return node.id

    @singledispatchmethod
    def optional_parameters(self, node: ast.AST, context: PythonTypeContext) -> set[str]:
        return set()

    @optional_parameters.register
    def function_optional_parameters(self, node: ast.FunctionDef, context: PythonTypeContext) -> set[str]:
        return self.argument_optional_parameters(
            node.args,
            PythonTypeContext(
                context.source, context.catalog, context.catalog.binding_scopes[node], frozenset()
            ).for_declaration(node),
        )

    @optional_parameters.register
    def async_function_optional_parameters(self, node: ast.AsyncFunctionDef, context: PythonTypeContext) -> set[str]:
        return self.argument_optional_parameters(
            node.args,
            PythonTypeContext(
                context.source, context.catalog, context.catalog.binding_scopes[node], frozenset()
            ).for_declaration(node),
        )

    def argument_optional_parameters(self, arguments: ast.arguments, context: PythonTypeContext) -> set[str]:
        positional = [*arguments.posonlyargs, *arguments.args]
        defaults_by_name = (
            {
                argument.arg: default
                for argument, default in zip(positional[-len(arguments.defaults) :], arguments.defaults, strict=True)
            }
            if arguments.defaults
            else {}
        )
        optional = {
            argument.arg
            for argument in [*positional, *arguments.kwonlyargs]
            if argument.annotation is not None and self.annotation_is_optional_dispatch(argument.annotation, context)
        }
        optional.update(name for name, default in defaults_by_name.items() if self.value_is_none_dispatch(default))
        optional.update(
            argument.arg
            for argument, default in zip(arguments.kwonlyargs, arguments.kw_defaults, strict=True)
            if default is not None and self.value_is_none_dispatch(default)
        )
        return optional

    @singledispatchmethod
    def source_modifiers(self, statement: ast.stmt, context: PythonTypeContext) -> tuple[SourceModifierKind, ...]:
        return ()

    @source_modifiers.register
    def annotated_modifiers(
        self, statement: ast.AnnAssign, context: PythonTypeContext
    ) -> tuple[SourceModifierKind, ...]:
        return self.annotation_modifiers(statement.annotation, context)

    @singledispatchmethod
    def annotation_modifiers(self, annotation: ast.expr, context: PythonTypeContext) -> tuple[SourceModifierKind, ...]:
        symbol = self.types.library_symbol(annotation, context)
        return (
            (SourceModifierKind.FINAL,)
            if symbol in (PythonLibrarySymbol.TYPING_FINAL, PythonLibrarySymbol.EXTENSIONS_FINAL)
            else ()
        )

    @annotation_modifiers.register
    def subscript_modifiers(
        self, annotation: ast.Subscript, context: PythonTypeContext
    ) -> tuple[SourceModifierKind, ...]:
        symbol = self.types.library_symbol(annotation.value, context)
        if symbol in (PythonLibrarySymbol.TYPING_CLASS_VARIABLE, PythonLibrarySymbol.EXTENSIONS_CLASS_VARIABLE):
            return self.annotation_modifiers(annotation.slice, context)
        return self.annotation_modifiers(annotation.value, context)


class PythonPropertyClassifier(ABC):
    @abstractmethod
    def classify(
        self,
        candidate: PythonPropertyCandidate,
        declaration_id: DeclarationIdentity,
        owner_declaration_id: DeclarationIdentity,
        member_kind: SourceMemberKind,
        placement: SourcePlacement,
        context: PythonTypeContext,
    ) -> SourceClassProperty:
        raise NotImplementedError


@injectable(as_type=PythonPropertyClassifier)
@dataclass(frozen=True)
class OrderedPythonPropertyClassifier(PythonPropertyClassifier):
    rules: Mapping[Hashable, PythonPropertyRule]

    def classify(
        self,
        candidate: PythonPropertyCandidate,
        declaration_id: DeclarationIdentity,
        owner_declaration_id: DeclarationIdentity,
        member_kind: SourceMemberKind,
        placement: SourcePlacement,
        context: PythonTypeContext,
    ) -> SourceClassProperty:
        for rule in sorted(self.rules.values(), key=lambda item: item.order):
            if rule.applies(candidate):
                return rule.classify(candidate, declaration_id, owner_declaration_id, member_kind, placement, context)
        raise ExtractorInvariantError(ExtractorInvariantViolation.UNCLASSIFIED_PROPERTY, candidate.name)
