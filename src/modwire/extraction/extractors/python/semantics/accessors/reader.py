import ast
from collections.abc import Callable, Hashable, Mapping
from dataclasses import dataclass
from functools import cached_property, singledispatchmethod
from typing import TypeGuard

from wireup import injectable

from ......shared.code.models.declarations.source_binding_kind import SourceBindingKind
from ......shared.code.models.source_types.kind import SourceTypeKind
from ....models.extractor_invariant_error import ExtractorInvariantError
from ....models.extractor_invariant_violation import ExtractorInvariantViolation
from ..library_symbol import PythonLibrarySymbol
from ..policies.source_type_reader import PythonSourceTypeReader
from .context import PythonAccessorContext
from .kind import PythonAccessorKind
from .ordinary import PythonOrdinaryMethod
from .resolved import PythonResolvedAccessor
from .rule import PythonAccessorRule
from .unresolved import PythonUnresolvedAccessor


@injectable
@dataclass(frozen=True)
class PythonAccessorReader:
    rules: Mapping[Hashable, PythonAccessorRule]
    types: PythonSourceTypeReader

    @cached_property
    def ordered_rules(self) -> tuple[PythonAccessorRule, ...]:
        return tuple(sorted(self.rules.values(), key=lambda item: item.order))

    @cached_property
    def symbols_dispatch(self) -> Callable[[ast.stmt, PythonAccessorContext], tuple[PythonLibrarySymbol, ...]]:
        return self.symbols

    @cached_property
    def decorator_dispatch(self) -> Callable[[ast.expr, PythonAccessorContext], PythonLibrarySymbol]:
        return self.decorator

    def read(
        self, context: PythonAccessorContext
    ) -> PythonOrdinaryMethod | PythonResolvedAccessor | PythonUnresolvedAccessor:
        symbols = self.symbols_dispatch(context.candidate.statement, context)
        for rule in self.ordered_rules:
            if rule.applies(symbols):
                result = rule.read(symbols)
                binding = (context.candidate.binding_scope, context.candidate.name)
                if self.is_resolved(result) and symbols[0] in (
                    PythonLibrarySymbol.BUILTIN_PROPERTY,
                    PythonLibrarySymbol.PROPERTY_GETTER,
                    PythonLibrarySymbol.PROPERTY_SETTER,
                ):
                    context.active_properties[binding] = context.types.catalog.scope_identities[
                        context.candidate.statement
                    ]
                elif binding in context.active_properties:
                    del context.active_properties[binding]
                return result
        raise ExtractorInvariantError(ExtractorInvariantViolation.UNCLASSIFIED_PROPERTY, context.candidate.name)

    def is_resolved(
        self, accessor: PythonOrdinaryMethod | PythonResolvedAccessor | PythonUnresolvedAccessor
    ) -> TypeGuard[PythonResolvedAccessor]:
        return accessor.kind is PythonAccessorKind.RESOLVED

    def is_unresolved(
        self, accessor: PythonOrdinaryMethod | PythonResolvedAccessor | PythonUnresolvedAccessor
    ) -> TypeGuard[PythonUnresolvedAccessor]:
        return accessor.kind is PythonAccessorKind.UNRESOLVED

    @singledispatchmethod
    def symbols(self, statement: ast.stmt, context: PythonAccessorContext) -> tuple[PythonLibrarySymbol, ...]:
        return ()

    @symbols.register(ast.FunctionDef)
    @symbols.register(ast.AsyncFunctionDef)
    def method_symbols(
        self, statement: ast.FunctionDef | ast.AsyncFunctionDef, context: PythonAccessorContext
    ) -> tuple[PythonLibrarySymbol, ...]:
        return tuple(self.decorator_dispatch(decorator, context) for decorator in statement.decorator_list)

    @singledispatchmethod
    def decorator(self, expression: ast.expr, context: PythonAccessorContext) -> PythonLibrarySymbol:
        return self.types.library_symbol(expression, context.types)

    @decorator.register
    def member_decorator(self, expression: ast.Attribute, context: PythonAccessorContext) -> PythonLibrarySymbol:
        candidate = context.candidate
        receiver = self.types.reference_form(expression.value, context.types)
        binding = (candidate.binding_scope, candidate.name)
        if (
            receiver.kind is SourceTypeKind.NAMED
            and receiver.name == candidate.name
            and binding in context.active_properties
        ):
            previous = context.types.catalog.previous_binding(
                candidate.name, candidate.binding_scope, context.types.catalog.scope_identities[candidate.statement]
            )
            if (
                previous.kind is SourceBindingKind.RESOLVED
                and previous.declaration_id == context.active_properties[binding]
            ):
                return context.types.catalog.library_member(PythonLibrarySymbol.BUILTIN_PROPERTY, expression.attr)
        symbol = self.types.library_symbol(expression, context.types)
        if symbol in (PythonLibrarySymbol.PROPERTY_GETTER, PythonLibrarySymbol.PROPERTY_SETTER):
            return PythonLibrarySymbol.UNRECOGNIZED
        return symbol
