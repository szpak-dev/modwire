import ast
import sys
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import cached_property, singledispatchmethod

from wireup import injectable

from ......shared.code.models.callables.source_parameter_kind import SourceParameterKind
from ......shared.code.models.callables.source_unsupported_parameter_metadata import SourceUnsupportedParameterMetadata
from ......shared.code.models.declarations.source_binding_kind import SourceBindingKind
from ......shared.code.models.declarations.source_modifier_kind import SourceModifierKind
from ......shared.code.models.declarations.source_resolved_target import SourceResolvedTarget
from ......shared.code.models.declarations.source_unresolved_reason import SourceUnresolvedReason
from ......shared.code.models.declarations.source_unresolved_target import SourceUnresolvedTarget
from ......shared.code.models.inventories.inventory_source_location import InventorySourceLocation
from ......shared.code.models.source_types.callable_form import SourceCallableTypeForm
from ......shared.code.models.source_types.callable_parameter_mode import SourceCallableTypeParameterMode
from ......shared.code.models.source_types.composite_form import SourceCompositeTypeForm
from ......shared.code.models.source_types.kind import SourceTypeKind
from ......shared.code.models.source_types.limitation_kind import SourceTypeLimitationKind
from ......shared.code.models.source_types.named_form import SourceNamedTypeForm
from ......shared.code.models.source_types.node import SourceTypeNode
from ......shared.code.models.source_types.observation import SourceTypeObservation
from ......shared.code.models.source_types.observed_type_syntax import SourceObservedTypeSyntax
from ......shared.code.models.source_types.payload_location_kind import SourcePayloadLocationKind
from ......shared.code.models.source_types.state_form import SourceTypeStateForm
from ......shared.code.models.source_types.syntax_kind import SourceTypeSyntaxKind
from ......shared.code.models.source_types.tuple_element_mode import SourceTupleElementMode
from ......shared.code.models.source_types.tuple_form import SourceTupleTypeForm
from ......shared.code.models.source_types.type_parameter import SourceTypeParameter
from ......shared.code.models.source_types.type_parameter_bound_kind import SourceTypeParameterBoundKind
from ......shared.code.models.source_types.type_parameter_kind import SourceTypeParameterKind
from ......shared.code.models.source_types.type_parameter_variance import SourceTypeParameterVariance
from ......shared.code.models.source_types.whole_payload_slot_location import SourceWholePayloadSlotLocation
from ....models.extractor_invariant_error import ExtractorInvariantError
from ....models.extractor_invariant_violation import ExtractorInvariantViolation
from ..library_symbol import PythonLibrarySymbol
from ..type_context import PythonTypeContext
from ..type_limitation import PythonTypeLimitation
from ..type_observation import PythonTypeObservation
from .parameter_metadata_reader import PythonParameterMetadataReader


@injectable
@dataclass(frozen=True)
class PythonSourceTypeReader:
    metadata: PythonParameterMetadataReader

    @cached_property
    def visit_dispatch(self) -> Callable[[ast.expr, PythonTypeContext, bool, str, bool], PythonTypeObservation]:
        return self.visit

    @cached_property
    def reference_form_dispatch(
        self,
    ) -> Callable[[ast.expr, PythonTypeContext], SourceNamedTypeForm | SourceTypeStateForm]:
        return self.reference_form

    @cached_property
    def absent(self) -> PythonTypeObservation:
        return PythonTypeObservation(
            root=SourceTypeNode(form=SourceTypeStateForm(kind=SourceTypeKind.ABSENT), children=()),
            limitations=(),
            is_optional=False,
            modifiers=(),
            is_class_variable=False,
        )

    def read(self, annotation: ast.expr | None, context: PythonTypeContext) -> SourceTypeObservation:
        return self.observe(annotation, context).type

    def read_result(self, annotation: ast.expr, context: PythonTypeContext) -> SourceTypeObservation:
        return self.visit_dispatch(annotation, context, True, context.source.content, True).type

    def observe(self, annotation: ast.expr | None, context: PythonTypeContext) -> PythonTypeObservation:
        if annotation is None:
            return self.absent
        key = (annotation, context.binding_scope, context.type_parameter_names)
        if key in context.catalog.type_observations:
            return context.catalog.type_observations[key]
        result = self.visit_dispatch(annotation, context, True, context.source.content, False)
        context.catalog.type_observations[key] = result
        return result

    @singledispatchmethod
    def visit(
        self, annotation: ast.expr, context: PythonTypeContext, located: bool, syntax_source: str, result_position: bool
    ) -> PythonTypeObservation:
        return self.unsupported(
            annotation, context, located, syntax_source, SourceTypeLimitationKind.UNSUPPORTED_SYNTAX
        )

    @visit.register
    def visit_name(
        self, annotation: ast.Name, context: PythonTypeContext, located: bool, syntax_source: str, result_position: bool
    ) -> PythonTypeObservation:
        return self.named_observation(self.named_form(annotation.id, context), context)

    @visit.register
    def visit_attribute(
        self,
        annotation: ast.Attribute,
        context: PythonTypeContext,
        located: bool,
        syntax_source: str,
        result_position: bool,
    ) -> PythonTypeObservation:
        form = self.reference_form_dispatch(annotation, context)
        if form.kind is not SourceTypeKind.NAMED:
            return self.unsupported(
                annotation, context, located, syntax_source, SourceTypeLimitationKind.UNSUPPORTED_SYNTAX
            )
        return self.named_observation(form, context)

    def named_observation(self, form: SourceNamedTypeForm, context: PythonTypeContext) -> PythonTypeObservation:
        key = (form.name, context.binding_scope, context.type_parameter_names)
        observations = context.catalog.named_observations
        if key not in observations:
            symbol = context.canonical_reference(form.name)
            observations[key] = PythonTypeObservation(
                root=SourceTypeNode(form=form, children=()),
                limitations=(),
                is_optional=False,
                modifiers=self.native_modifiers(symbol),
                is_class_variable=self.class_variable(symbol),
            )
        return observations[key]

    @visit.register
    def visit_subscript(
        self,
        annotation: ast.Subscript,
        context: PythonTypeContext,
        located: bool,
        syntax_source: str,
        result_position: bool,
    ) -> PythonTypeObservation:
        head = self.reference_form_dispatch(annotation.value, context)
        if head.kind is not SourceTypeKind.NAMED:
            return self.unsupported(
                annotation, context, located, syntax_source, SourceTypeLimitationKind.UNSUPPORTED_SYNTAX
            )
        canonical = context.canonical_reference(head.name)
        arguments = self.arguments(annotation.slice)
        if canonical in (PythonLibrarySymbol.TYPING_CALLABLE, PythonLibrarySymbol.COLLECTIONS_CALLABLE):
            if len(arguments) != 2:
                return self.unsupported(
                    annotation, context, located, syntax_source, SourceTypeLimitationKind.UNSUPPORTED_SYNTAX
                )
            return self.callable(arguments[0], arguments[1], context, located, syntax_source)
        if (
            canonical
            in (
                PythonLibrarySymbol.TYPING_FINAL,
                PythonLibrarySymbol.EXTENSIONS_FINAL,
                PythonLibrarySymbol.TYPING_CLASS_VARIABLE,
                PythonLibrarySymbol.EXTENSIONS_CLASS_VARIABLE,
            )
            and len(arguments) != 1
        ):
            return self.unsupported(
                annotation, context, located, syntax_source, SourceTypeLimitationKind.UNSUPPORTED_SYNTAX
            )
        form: SourceNamedTypeForm | SourceCompositeTypeForm | SourceTupleTypeForm = head
        if canonical == PythonLibrarySymbol.TYPING_UNION:
            if len(arguments) < 2:
                return self.unsupported(
                    annotation, context, located, syntax_source, SourceTypeLimitationKind.UNSUPPORTED_SYNTAX
                )
            form = SourceCompositeTypeForm(kind=SourceTypeKind.UNION)
        elif canonical == PythonLibrarySymbol.TYPING_OPTIONAL:
            if len(arguments) != 1:
                return self.unsupported(
                    annotation, context, located, syntax_source, SourceTypeLimitationKind.UNSUPPORTED_SYNTAX
                )
            form = SourceCompositeTypeForm(kind=SourceTypeKind.NULLABLE)
        elif canonical in (PythonLibrarySymbol.BUILTIN_TUPLE, PythonLibrarySymbol.TYPING_TUPLE):
            mode = SourceTupleElementMode.FIXED
            if len(arguments) == 2 and self.is_repetition(arguments[1]):
                mode = SourceTupleElementMode.REPEATED
                arguments = arguments[:1]
            form = SourceTupleTypeForm(kind=SourceTypeKind.TUPLE, element_mode=mode)
        if canonical in (PythonLibrarySymbol.TYPING_LITERAL, PythonLibrarySymbol.EXTENSIONS_LITERAL):
            children = tuple(self.literal_argument(argument, context, located, syntax_source) for argument in arguments)
        elif canonical in (PythonLibrarySymbol.TYPING_ANNOTATED, PythonLibrarySymbol.EXTENSIONS_ANNOTATED):
            if len(arguments) < 2:
                return self.unsupported(
                    annotation, context, located, syntax_source, SourceTypeLimitationKind.UNSUPPORTED_SYNTAX
                )
            children = (
                self.visit_dispatch(arguments[0], context, located, syntax_source, False),
                *(
                    self.unsupported(
                        argument, context, located, syntax_source, SourceTypeLimitationKind.UNSUPPORTED_SYNTAX
                    )
                    for argument in arguments[1:]
                ),
            )
        else:
            children = tuple(
                self.visit_dispatch(argument, context, located, syntax_source, False) for argument in arguments
            )
        if (
            canonical
            in (
                PythonLibrarySymbol.TYPING_ANNOTATED,
                PythonLibrarySymbol.EXTENSIONS_ANNOTATED,
                PythonLibrarySymbol.TYPING_FINAL,
                PythonLibrarySymbol.EXTENSIONS_FINAL,
                PythonLibrarySymbol.TYPING_CLASS_VARIABLE,
                PythonLibrarySymbol.EXTENSIONS_CLASS_VARIABLE,
            )
            and children
        ):
            return self.combine(
                form,
                children,
                children[0].is_optional,
                tuple(dict.fromkeys((*self.native_modifiers(canonical), *children[0].modifiers))),
                self.class_variable(canonical) or children[0].is_class_variable,
            )
        return self.combine(form, children, False, (), False)

    def literal_argument(
        self, argument: ast.expr, context: PythonTypeContext, located: bool, syntax_source: str
    ) -> PythonTypeObservation:
        reference = self.reference_form_dispatch(argument, context)
        if reference.kind is SourceTypeKind.NAMED:
            owner, separator, member = reference.name.rpartition(".")
            root = owner.partition(".")[0]
            if separator and root not in context.type_parameter_names and root not in context.visible_names():
                target, scope = context.catalog.resolve(owner, context.binding_scope)
                if target.kind is SourceBindingKind.RESOLVED:
                    key = (target.declaration_id, member)
                    if key in context.catalog.enum_members:
                        return PythonTypeObservation(
                            root=SourceTypeNode(form=context.catalog.enum_members[key], children=()),
                            limitations=(),
                            is_optional=False,
                            modifiers=(),
                            is_class_variable=False,
                        )
                elif target.reason is SourceUnresolvedReason.EXTERNAL:
                    imported = context.catalog.imported_member(owner, member, scope)
                    if imported.kind is SourceTypeKind.IMPORTED_MEMBER:
                        limitation = self.limitation(
                            argument, context, located, syntax_source, SourceTypeLimitationKind.UNRESOLVED_MEMBER
                        )
                        return PythonTypeObservation(
                            root=SourceTypeNode(form=imported, children=()),
                            limitations=(limitation,),
                            is_optional=False,
                            modifiers=(),
                            is_class_variable=False,
                        )
        return self.unsupported(argument, context, located, syntax_source, SourceTypeLimitationKind.UNSUPPORTED_SYNTAX)

    def class_variable(self, symbol: PythonLibrarySymbol) -> bool:
        return symbol in (PythonLibrarySymbol.TYPING_CLASS_VARIABLE, PythonLibrarySymbol.EXTENSIONS_CLASS_VARIABLE)

    @singledispatchmethod
    def is_repetition(self, expression: ast.expr) -> bool:
        return False

    @is_repetition.register
    def constant_repetition(self, expression: ast.Constant) -> bool:
        value: object = expression.value
        return value is Ellipsis

    def native_modifiers(self, symbol: PythonLibrarySymbol) -> tuple[SourceModifierKind, ...]:
        return (
            (SourceModifierKind.FINAL,)
            if symbol in (PythonLibrarySymbol.TYPING_FINAL, PythonLibrarySymbol.EXTENSIONS_FINAL)
            else ()
        )

    @visit.register
    def visit_binary(
        self,
        annotation: ast.BinOp,
        context: PythonTypeContext,
        located: bool,
        syntax_source: str,
        result_position: bool,
    ) -> PythonTypeObservation:
        return self.binary_type(annotation.op, annotation, context, located, syntax_source)

    @singledispatchmethod
    def binary_type(
        self,
        operator: ast.operator,
        annotation: ast.BinOp,
        context: PythonTypeContext,
        located: bool,
        syntax_source: str,
    ) -> PythonTypeObservation:
        return self.unsupported(
            annotation, context, located, syntax_source, SourceTypeLimitationKind.UNSUPPORTED_SYNTAX
        )

    @binary_type.register
    def union_type(
        self,
        operator: ast.BitOr,
        annotation: ast.BinOp,
        context: PythonTypeContext,
        located: bool,
        syntax_source: str,
    ) -> PythonTypeObservation:
        return self.combine(
            SourceCompositeTypeForm(kind=SourceTypeKind.UNION),
            (
                self.visit_dispatch(annotation.left, context, located, syntax_source, False),
                self.visit_dispatch(annotation.right, context, located, syntax_source, False),
            ),
            False,
            (),
            False,
        )

    @visit.register
    def visit_constant(
        self,
        annotation: ast.Constant,
        context: PythonTypeContext,
        located: bool,
        syntax_source: str,
        result_position: bool,
    ) -> PythonTypeObservation:
        value: object = annotation.value
        if value is None:
            form = (
                SourceTypeStateForm(kind=SourceTypeKind.NO_RESULT)
                if result_position
                else self.named_form("None", context)
            )
            return PythonTypeObservation(
                root=SourceTypeNode(form=form, children=()),
                limitations=(),
                is_optional=not result_position,
                modifiers=(),
                is_class_variable=False,
            )
        return self.quoted_type(value, annotation, context, located, syntax_source, result_position)

    @singledispatchmethod
    def quoted_type(
        self,
        value: object,
        annotation: ast.Constant,
        context: PythonTypeContext,
        located: bool,
        syntax_source: str,
        result_position: bool,
    ) -> PythonTypeObservation:
        return self.unsupported(
            annotation, context, located, syntax_source, SourceTypeLimitationKind.UNSUPPORTED_SYNTAX
        )

    @quoted_type.register
    def quoted_string_type(
        self,
        value: str,
        annotation: ast.Constant,
        context: PythonTypeContext,
        located: bool,
        syntax_source: str,
        result_position: bool,
    ) -> PythonTypeObservation:
        try:
            quoted = ast.parse(value, mode="eval")
        except SyntaxError:
            return self.unsupported(
                annotation, context, located, syntax_source, SourceTypeLimitationKind.INVALID_TYPE_SYNTAX
            )
        return self.visit_dispatch(quoted.body, context, False, value, result_position)

    @singledispatchmethod
    def callable(
        self, parameters: ast.expr, result: ast.expr, context: PythonTypeContext, located: bool, syntax_source: str
    ) -> PythonTypeObservation:
        parameter = self.visit_dispatch(parameters, context, located, syntax_source, False)
        if parameter.root.form.kind is not SourceTypeKind.UNSUPPORTED:
            parameter = replace(
                parameter,
                limitations=(
                    self.limitation(
                        parameters, context, located, syntax_source, SourceTypeLimitationKind.UNSUPPORTED_SYNTAX
                    ),
                    *parameter.limitations,
                ),
            )
        return self.combine(
            SourceCallableTypeForm(
                kind=SourceTypeKind.CALLABLE,
                parameter_mode=SourceCallableTypeParameterMode.ORDERED,
                parameter_metadata=(SourceUnsupportedParameterMetadata(kind=SourceParameterKind.UNSUPPORTED),),
            ),
            (
                parameter,
                self.visit_dispatch(result, context, located, syntax_source, True),
            ),
            False,
            (),
            False,
        )

    @callable.register
    def callable_list(
        self, parameters: ast.List, result: ast.expr, context: PythonTypeContext, located: bool, syntax_source: str
    ) -> PythonTypeObservation:
        return self.combine(
            SourceCallableTypeForm(
                kind=SourceTypeKind.CALLABLE,
                parameter_mode=SourceCallableTypeParameterMode.ORDERED,
                parameter_metadata=self.metadata.callable_type(parameters, context.source),
            ),
            (
                *tuple(self.visit_dispatch(item, context, located, syntax_source, False) for item in parameters.elts),
                self.visit_dispatch(result, context, located, syntax_source, True),
            ),
            False,
            (),
            False,
        )

    @callable.register
    def callable_constant(
        self, parameters: ast.Constant, result: ast.expr, context: PythonTypeContext, located: bool, syntax_source: str
    ) -> PythonTypeObservation:
        value: object = parameters.value
        if value is Ellipsis:
            return self.combine(
                SourceCallableTypeForm(
                    kind=SourceTypeKind.CALLABLE,
                    parameter_mode=SourceCallableTypeParameterMode.UNSPECIFIED,
                    parameter_metadata=(),
                ),
                (self.visit_dispatch(result, context, located, syntax_source, True),),
                False,
                (),
                False,
            )
        return self.combine(
            SourceCallableTypeForm(
                kind=SourceTypeKind.CALLABLE,
                parameter_mode=SourceCallableTypeParameterMode.ORDERED,
                parameter_metadata=(SourceUnsupportedParameterMetadata(kind=SourceParameterKind.UNSUPPORTED),),
            ),
            (
                self.unsupported(
                    parameters, context, located, syntax_source, SourceTypeLimitationKind.UNSUPPORTED_SYNTAX
                ),
                self.visit_dispatch(result, context, located, syntax_source, True),
            ),
            False,
            (),
            False,
        )

    def combine(
        self,
        form: SourceNamedTypeForm | SourceCompositeTypeForm | SourceTupleTypeForm | SourceCallableTypeForm,
        children: tuple[PythonTypeObservation, ...],
        is_optional: bool,
        modifiers: tuple[SourceModifierKind, ...],
        is_class_variable: bool,
    ) -> PythonTypeObservation:
        return PythonTypeObservation(
            root=SourceTypeNode(form=form, children=tuple(child.root for child in children)),
            limitations=(),
            limitation_children=tuple(
                (index, child) for index, child in enumerate(children) if child.limitations or child.limitation_children
            ),
            is_optional=is_optional
            or form.kind is SourceTypeKind.NULLABLE
            or (form.kind is SourceTypeKind.UNION and any(child.is_optional for child in children)),
            modifiers=modifiers,
            is_class_variable=is_class_variable,
        )

    def unsupported(
        self,
        annotation: ast.expr,
        context: PythonTypeContext,
        located: bool,
        syntax_source: str,
        reason: SourceTypeLimitationKind,
    ) -> PythonTypeObservation:
        return PythonTypeObservation(
            root=SourceTypeNode(form=SourceTypeStateForm(kind=SourceTypeKind.UNSUPPORTED), children=()),
            limitations=(self.limitation(annotation, context, located, syntax_source, reason),),
            is_optional=False,
            modifiers=(),
            is_class_variable=False,
        )

    def limitation(
        self,
        annotation: ast.expr,
        context: PythonTypeContext,
        located: bool,
        syntax_source: str,
        reason: SourceTypeLimitationKind,
    ) -> PythonTypeLimitation:
        location: InventorySourceLocation | SourceWholePayloadSlotLocation
        if located:
            if annotation.end_lineno is None:
                raise ExtractorInvariantError(
                    ExtractorInvariantViolation.MISSING_AUTHORED_SOURCE_SYNTAX, context.source.path
                )
            location = InventorySourceLocation(start_line=annotation.lineno, end_line=annotation.end_lineno)
            text = context.source.source_segment(annotation)
        else:
            location = SourceWholePayloadSlotLocation(kind=SourcePayloadLocationKind.WHOLE_SLOT)
            text = ast.get_source_segment(syntax_source, annotation)
        if not text:
            raise ExtractorInvariantError(
                ExtractorInvariantViolation.MISSING_AUTHORED_SOURCE_SYNTAX, context.source.path
            )
        syntax = SourceObservedTypeSyntax(kind=SourceTypeSyntaxKind.OBSERVED, expression=text)
        return PythonTypeLimitation(reason=reason, location=location, syntax=syntax)

    @singledispatchmethod
    def library_symbol(self, expression: ast.expr, context: PythonTypeContext) -> PythonLibrarySymbol:
        return PythonLibrarySymbol.UNRECOGNIZED

    @library_symbol.register
    def library_name(self, expression: ast.Name, context: PythonTypeContext) -> PythonLibrarySymbol:
        return context.canonical_reference(expression.id)

    @library_symbol.register
    def library_attribute(self, expression: ast.Attribute, context: PythonTypeContext) -> PythonLibrarySymbol:
        return context.canonical_reference(ast.unparse(expression))

    @singledispatchmethod
    def callable_decorators(self, node: ast.AST, context: PythonTypeContext) -> tuple[PythonLibrarySymbol, ...]:
        return ()

    @callable_decorators.register(ast.FunctionDef)
    @callable_decorators.register(ast.AsyncFunctionDef)
    def function_decorators(
        self, node: ast.FunctionDef | ast.AsyncFunctionDef, context: PythonTypeContext
    ) -> tuple[PythonLibrarySymbol, ...]:
        return tuple(self.library_symbol(item, context) for item in node.decorator_list)

    @singledispatchmethod
    def annotation_symbol(self, annotation: ast.expr, context: PythonTypeContext) -> PythonLibrarySymbol:
        return self.library_symbol(annotation, context)

    @annotation_symbol.register
    def subscript_symbol(self, annotation: ast.Subscript, context: PythonTypeContext) -> PythonLibrarySymbol:
        return self.library_symbol(annotation.value, context)

    def named_form(self, name: str, context: PythonTypeContext) -> SourceNamedTypeForm:
        key = (name, context.binding_scope, context.type_parameter_names)
        forms = context.catalog.named_forms
        if key not in forms:
            forms[key] = SourceNamedTypeForm(
                kind=SourceTypeKind.NAMED, name=name, target=self.type_target(name, context)
            )
        return forms[key]

    def type_target(self, name: str, context: PythonTypeContext) -> SourceResolvedTarget | SourceUnresolvedTarget:
        root = name.partition(".")[0]
        if root in context.type_parameter_names or root in context.visible_names():
            return SourceUnresolvedTarget(reason=SourceUnresolvedReason.UNOBSERVED)
        target, scope = context.catalog.resolve(name, context.binding_scope)
        if target.kind is SourceBindingKind.RESOLVED:
            if target.declaration_id.family.is_type():
                return target
            return SourceUnresolvedTarget(reason=SourceUnresolvedReason.DYNAMIC)
        if target.reason is SourceUnresolvedReason.EXTERNAL:
            key = (scope, root)
            if scope in context.catalog.wildcard_scopes or key not in context.catalog.import_bindings:
                return SourceUnresolvedTarget(reason=SourceUnresolvedReason.UNOBSERVED)
            if key in context.catalog.assignment_bindings or key in context.catalog.library_shadowed_bindings:
                return SourceUnresolvedTarget(reason=SourceUnresolvedReason.DYNAMIC)
            if (key in context.catalog.bindings and context.catalog.bindings[key]) or len(
                context.catalog.import_bindings[key]
            ) != 1:
                return SourceUnresolvedTarget(reason=SourceUnresolvedReason.AMBIGUOUS)
        return target

    @singledispatchmethod
    def reference_form(
        self, annotation: ast.expr, context: PythonTypeContext
    ) -> SourceNamedTypeForm | SourceTypeStateForm:
        return SourceTypeStateForm(kind=SourceTypeKind.UNSUPPORTED)

    @reference_form.register
    def name_reference_form(
        self, annotation: ast.Name, context: PythonTypeContext
    ) -> SourceNamedTypeForm | SourceTypeStateForm:
        return self.named_form(annotation.id, context)

    @reference_form.register
    def attribute_reference_form(
        self, annotation: ast.Attribute, context: PythonTypeContext
    ) -> SourceNamedTypeForm | SourceTypeStateForm:
        parent = self.reference_form_dispatch(annotation.value, context)
        if parent.kind is SourceTypeKind.NAMED:
            return self.named_form(f"{parent.name}.{annotation.attr}", context)
        return parent

    @singledispatchmethod
    def arguments(self, annotation: ast.expr) -> tuple[ast.expr, ...]:
        return (annotation,)

    @arguments.register
    def tuple_arguments(self, annotation: ast.Tuple) -> tuple[ast.expr, ...]:
        return tuple(annotation.elts)

    def type_parameters(
        self, parameters: tuple[ast.type_param, ...], context: PythonTypeContext
    ) -> tuple[SourceTypeParameter, ...]:
        return tuple(self.type_parameter(parameter, context) for parameter in parameters)

    @singledispatchmethod
    def type_parameter(self, parameter: ast.type_param, context: PythonTypeContext) -> SourceTypeParameter:
        raise ExtractorInvariantError(ExtractorInvariantViolation.UNCLASSIFIED_TYPE_PARAMETER, context.source.path)

    @type_parameter.register
    def type_variable(self, parameter: ast.TypeVar, context: PythonTypeContext) -> SourceTypeParameter:
        bounds: tuple[SourceTypeObservation, ...] = ()
        bound_kind = SourceTypeParameterBoundKind.NONE
        if parameter.bound is not None:
            bound_kind, bounds = self.type_bounds(parameter.bound, context)
        return SourceTypeParameter(
            name=parameter.name,
            kind=SourceTypeParameterKind.TYPE,
            bound_kind=bound_kind,
            bounds=bounds,
            default=self.read(parameter.default_value if sys.version_info >= (3, 13) else None, context),
            variance=SourceTypeParameterVariance.UNDECLARED,
        )

    @singledispatchmethod
    def type_bounds(
        self, bound: ast.expr, context: PythonTypeContext
    ) -> tuple[SourceTypeParameterBoundKind, tuple[SourceTypeObservation, ...]]:
        return SourceTypeParameterBoundKind.UPPER, (self.read(bound, context),)

    @type_bounds.register
    def constrained_type_bounds(
        self, bound: ast.Tuple, context: PythonTypeContext
    ) -> tuple[SourceTypeParameterBoundKind, tuple[SourceTypeObservation, ...]]:
        if len(bound.elts) < 2:
            invalid = self.unsupported(
                bound, context, True, context.source.content, SourceTypeLimitationKind.INVALID_TYPE_SYNTAX
            )
            return SourceTypeParameterBoundKind.CONSTRAINTS, (invalid.type,)
        return SourceTypeParameterBoundKind.CONSTRAINTS, tuple(self.read(item, context) for item in bound.elts)

    @type_parameter.register
    def type_sequence(self, parameter: ast.TypeVarTuple, context: PythonTypeContext) -> SourceTypeParameter:
        return SourceTypeParameter(
            name=parameter.name,
            kind=SourceTypeParameterKind.TYPE_SEQUENCE,
            bound_kind=SourceTypeParameterBoundKind.NONE,
            bounds=(),
            default=self.read(parameter.default_value if sys.version_info >= (3, 13) else None, context),
            variance=SourceTypeParameterVariance.UNDECLARED,
        )

    @type_parameter.register
    def parameter_list(self, parameter: ast.ParamSpec, context: PythonTypeContext) -> SourceTypeParameter:
        return SourceTypeParameter(
            name=parameter.name,
            kind=SourceTypeParameterKind.PARAMETER_LIST,
            bound_kind=SourceTypeParameterBoundKind.NONE,
            bounds=(),
            default=self.read(parameter.default_value if sys.version_info >= (3, 13) else None, context),
            variance=SourceTypeParameterVariance.UNDECLARED,
        )
