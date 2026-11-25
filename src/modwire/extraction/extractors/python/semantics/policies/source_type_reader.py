import ast
import sys
from dataclasses import dataclass
from functools import singledispatchmethod

from wireup import injectable

from ......shared.code.models.callables.source_parameter_kind import SourceParameterKind
from ......shared.code.models.callables.source_unsupported_parameter_metadata import SourceUnsupportedParameterMetadata
from ......shared.code.models.inventories.inventory_source_location import InventorySourceLocation
from ......shared.code.models.source_types.callable_form import SourceCallableTypeForm
from ......shared.code.models.source_types.callable_parameter_mode import SourceCallableTypeParameterMode
from ......shared.code.models.source_types.composite_form import SourceCompositeTypeForm
from ......shared.code.models.source_types.kind import SourceTypeKind
from ......shared.code.models.source_types.limitation import SourceTypeLimitation
from ......shared.code.models.source_types.limitation_kind import SourceTypeLimitationKind
from ......shared.code.models.source_types.named_form import SourceNamedTypeForm
from ......shared.code.models.source_types.node import SourceTypeNode
from ......shared.code.models.source_types.observation import SourceTypeObservation
from ......shared.code.models.source_types.observed_type_syntax import SourceObservedTypeSyntax
from ......shared.code.models.source_types.payload_location_kind import SourcePayloadLocationKind
from ......shared.code.models.source_types.state_form import SourceTypeStateForm
from ......shared.code.models.source_types.syntax_kind import SourceTypeSyntaxKind
from ......shared.code.models.source_types.type_parameter import SourceTypeParameter
from ......shared.code.models.source_types.type_parameter_bound_kind import SourceTypeParameterBoundKind
from ......shared.code.models.source_types.type_parameter_kind import SourceTypeParameterKind
from ......shared.code.models.source_types.type_parameter_variance import SourceTypeParameterVariance
from ......shared.code.models.source_types.whole_payload_slot_location import SourceWholePayloadSlotLocation
from ....models.extractor_invariant_error import ExtractorInvariantError
from ....models.extractor_invariant_violation import ExtractorInvariantViolation
from ..library_symbol import PythonLibrarySymbol
from ..type_context import PythonTypeContext
from .parameter_metadata_reader import PythonParameterMetadataReader


@injectable
@dataclass(frozen=True)
class PythonSourceTypeReader:
    metadata: PythonParameterMetadataReader

    def read(self, annotation: ast.expr | None, context: PythonTypeContext) -> SourceTypeObservation:
        if annotation is None:
            root = SourceTypeNode(form=SourceTypeStateForm(kind=SourceTypeKind.ABSENT), children=())
            return SourceTypeObservation(root=root, limitations=())
        root, limitations = self.visit(annotation, context, True, context.source.content)
        return SourceTypeObservation(root=root, limitations=limitations)

    @singledispatchmethod
    def visit(
        self, annotation: ast.expr, context: PythonTypeContext, located: bool, syntax_source: str
    ) -> tuple[SourceTypeNode, tuple[SourceTypeLimitation, ...]]:
        return self.unsupported(annotation, context, located, syntax_source)

    @visit.register
    def visit_name(
        self, annotation: ast.Name, context: PythonTypeContext, located: bool, syntax_source: str
    ) -> tuple[SourceTypeNode, tuple[SourceTypeLimitation, ...]]:
        return SourceTypeNode(form=SourceNamedTypeForm(kind=SourceTypeKind.NAMED, name=annotation.id), children=()), ()

    @visit.register
    def visit_attribute(
        self, annotation: ast.Attribute, context: PythonTypeContext, located: bool, syntax_source: str
    ) -> tuple[SourceTypeNode, tuple[SourceTypeLimitation, ...]]:
        form = self.reference_form(annotation)
        if form.kind is not SourceTypeKind.NAMED:
            return self.unsupported(annotation, context, located, syntax_source)
        return SourceTypeNode(form=form, children=()), ()

    @visit.register
    def visit_subscript(
        self, annotation: ast.Subscript, context: PythonTypeContext, located: bool, syntax_source: str
    ) -> tuple[SourceTypeNode, tuple[SourceTypeLimitation, ...]]:
        head = self.reference_form(annotation.value)
        if head.kind is not SourceTypeKind.NAMED:
            return self.unsupported(annotation, context, located, syntax_source)
        canonical = context.canonical_reference(head.name)
        arguments = self.arguments(annotation.slice)
        if canonical in (PythonLibrarySymbol.TYPING_CALLABLE, PythonLibrarySymbol.COLLECTIONS_CALLABLE):
            if len(arguments) != 2:
                return self.unsupported(annotation, context, located, syntax_source)
            return self.callable(arguments[0], arguments[1], context, located, syntax_source)
        form: SourceNamedTypeForm | SourceCompositeTypeForm = head
        if canonical == PythonLibrarySymbol.TYPING_UNION:
            if len(arguments) < 2:
                return self.unsupported(annotation, context, located, syntax_source)
            form = SourceCompositeTypeForm(kind=SourceTypeKind.UNION)
        elif canonical == PythonLibrarySymbol.TYPING_OPTIONAL:
            if len(arguments) != 1:
                return self.unsupported(annotation, context, located, syntax_source)
            form = SourceCompositeTypeForm(kind=SourceTypeKind.NULLABLE)
        elif canonical in (PythonLibrarySymbol.BUILTIN_TUPLE, PythonLibrarySymbol.TYPING_TUPLE):
            form = SourceCompositeTypeForm(kind=SourceTypeKind.TUPLE)
        if canonical in (PythonLibrarySymbol.TYPING_LITERAL, PythonLibrarySymbol.EXTENSIONS_LITERAL):
            children = tuple(self.unsupported(argument, context, located, syntax_source) for argument in arguments)
        elif canonical in (PythonLibrarySymbol.TYPING_ANNOTATED, PythonLibrarySymbol.EXTENSIONS_ANNOTATED):
            if len(arguments) < 2:
                return self.unsupported(annotation, context, located, syntax_source)
            children = (
                self.visit(arguments[0], context, located, syntax_source),
                *(self.unsupported(argument, context, located, syntax_source) for argument in arguments[1:]),
            )
        else:
            children = tuple(self.visit(argument, context, located, syntax_source) for argument in arguments)
        return self.combine(form, children)

    @visit.register
    def visit_binary(
        self, annotation: ast.BinOp, context: PythonTypeContext, located: bool, syntax_source: str
    ) -> tuple[SourceTypeNode, tuple[SourceTypeLimitation, ...]]:
        if not isinstance(annotation.op, ast.BitOr):
            return self.unsupported(annotation, context, located, syntax_source)
        return self.combine(
            SourceCompositeTypeForm(kind=SourceTypeKind.UNION),
            (
                self.visit(annotation.left, context, located, syntax_source),
                self.visit(annotation.right, context, located, syntax_source),
            ),
        )

    @visit.register
    def visit_constant(
        self, annotation: ast.Constant, context: PythonTypeContext, located: bool, syntax_source: str
    ) -> tuple[SourceTypeNode, tuple[SourceTypeLimitation, ...]]:
        value: object = annotation.value
        if value is None:
            return SourceTypeNode(form=SourceNamedTypeForm(kind=SourceTypeKind.NAMED, name="None"), children=()), ()
        if not isinstance(value, str):
            return self.unsupported(annotation, context, located, syntax_source)
        try:
            quoted = ast.parse(value, mode="eval")
        except SyntaxError:
            return self.unsupported(
                annotation, context, located, syntax_source, SourceTypeLimitationKind.INVALID_TYPE_SYNTAX
            )
        return self.visit(quoted.body, context, False, value)

    @singledispatchmethod
    def callable(
        self, parameters: ast.expr, result: ast.expr, context: PythonTypeContext, located: bool, syntax_source: str
    ) -> tuple[SourceTypeNode, tuple[SourceTypeLimitation, ...]]:
        parameter, limitations = self.visit(parameters, context, located, syntax_source)
        if parameter.form.kind is not SourceTypeKind.UNSUPPORTED:
            limitations = (self.limitation(parameters, context, located, syntax_source), *limitations)
        return self.combine(
            SourceCallableTypeForm(
                kind=SourceTypeKind.CALLABLE,
                parameter_mode=SourceCallableTypeParameterMode.ORDERED,
                parameter_metadata=(SourceUnsupportedParameterMetadata(kind=SourceParameterKind.UNSUPPORTED),),
            ),
            ((parameter, limitations), self.visit(result, context, located, syntax_source)),
        )

    @callable.register
    def callable_list(
        self, parameters: ast.List, result: ast.expr, context: PythonTypeContext, located: bool, syntax_source: str
    ) -> tuple[SourceTypeNode, tuple[SourceTypeLimitation, ...]]:
        return self.combine(
            SourceCallableTypeForm(
                kind=SourceTypeKind.CALLABLE,
                parameter_mode=SourceCallableTypeParameterMode.ORDERED,
                parameter_metadata=self.metadata.callable_type(parameters, context.source),
            ),
            (
                *tuple(self.visit(item, context, located, syntax_source) for item in parameters.elts),
                self.visit(result, context, located, syntax_source),
            ),
        )

    @callable.register
    def callable_constant(
        self, parameters: ast.Constant, result: ast.expr, context: PythonTypeContext, located: bool, syntax_source: str
    ) -> tuple[SourceTypeNode, tuple[SourceTypeLimitation, ...]]:
        value: object = parameters.value
        if value is Ellipsis:
            return self.combine(
                SourceCallableTypeForm(
                    kind=SourceTypeKind.CALLABLE,
                    parameter_mode=SourceCallableTypeParameterMode.UNSPECIFIED,
                    parameter_metadata=(),
                ),
                (self.visit(result, context, located, syntax_source),),
            )
        return self.combine(
            SourceCallableTypeForm(
                kind=SourceTypeKind.CALLABLE,
                parameter_mode=SourceCallableTypeParameterMode.ORDERED,
                parameter_metadata=(SourceUnsupportedParameterMetadata(kind=SourceParameterKind.UNSUPPORTED),),
            ),
            (
                self.unsupported(parameters, context, located, syntax_source),
                self.visit(result, context, located, syntax_source),
            ),
        )

    def combine(
        self,
        form: SourceNamedTypeForm | SourceCompositeTypeForm | SourceCallableTypeForm,
        children: tuple[tuple[SourceTypeNode, tuple[SourceTypeLimitation, ...]], ...],
    ) -> tuple[SourceTypeNode, tuple[SourceTypeLimitation, ...]]:
        return (
            SourceTypeNode(form=form, children=tuple(child for child, _ in children)),
            tuple(
                limitation.model_copy(update={"node_path": (index, *limitation.node_path)})
                for index, (_, limitations) in enumerate(children)
                for limitation in limitations
            ),
        )

    def unsupported(
        self,
        annotation: ast.expr,
        context: PythonTypeContext,
        located: bool,
        syntax_source: str,
        reason: SourceTypeLimitationKind = SourceTypeLimitationKind.UNSUPPORTED_SYNTAX,
    ) -> tuple[SourceTypeNode, tuple[SourceTypeLimitation, ...]]:
        return (
            SourceTypeNode(form=SourceTypeStateForm(kind=SourceTypeKind.UNSUPPORTED), children=()),
            (self.limitation(annotation, context, located, syntax_source, reason),),
        )

    def limitation(
        self,
        annotation: ast.expr,
        context: PythonTypeContext,
        located: bool,
        syntax_source: str,
        reason: SourceTypeLimitationKind = SourceTypeLimitationKind.UNSUPPORTED_SYNTAX,
    ) -> SourceTypeLimitation:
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
        return SourceTypeLimitation(node_path=(), reason=reason, location=location, syntax=syntax)

    def library_symbol(self, expression: ast.expr, context: PythonTypeContext) -> PythonLibrarySymbol:
        form = self.reference_form(expression)
        if form.kind is SourceTypeKind.NAMED:
            return context.canonical_reference(form.name)
        return PythonLibrarySymbol.UNRECOGNIZED

    @singledispatchmethod
    def reference_form(self, annotation: ast.expr) -> SourceNamedTypeForm | SourceTypeStateForm:
        return SourceTypeStateForm(kind=SourceTypeKind.UNSUPPORTED)

    @reference_form.register
    def name_reference_form(self, annotation: ast.Name) -> SourceNamedTypeForm | SourceTypeStateForm:
        return SourceNamedTypeForm(kind=SourceTypeKind.NAMED, name=annotation.id)

    @reference_form.register
    def attribute_reference_form(self, annotation: ast.Attribute) -> SourceNamedTypeForm | SourceTypeStateForm:
        parent = self.reference_form(annotation.value)
        if parent.kind is SourceTypeKind.NAMED:
            return SourceNamedTypeForm(kind=SourceTypeKind.NAMED, name=f"{parent.name}.{annotation.attr}")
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
            if isinstance(parameter.bound, ast.Tuple):
                bounds = tuple(self.read(bound, context) for bound in parameter.bound.elts)
                bound_kind = SourceTypeParameterBoundKind.CONSTRAINTS
            else:
                bounds = (self.read(parameter.bound, context),)
                bound_kind = SourceTypeParameterBoundKind.UPPER
        return SourceTypeParameter(
            name=parameter.name,
            kind=SourceTypeParameterKind.TYPE,
            bound_kind=bound_kind,
            bounds=bounds,
            default=self.read(parameter.default_value if sys.version_info >= (3, 13) else None, context),
            variance=SourceTypeParameterVariance.UNDECLARED,
        )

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
