import ast
from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property, singledispatchmethod

from wireup import injectable

from ......shared.code.models.callables.source_callable_kind import SourceCallableKind
from ...observations.callable_candidate import PythonCallableCandidate
from ..library_symbol import PythonLibrarySymbol
from ..type_context import PythonTypeContext
from .classifier import PythonCallableRule


@injectable(as_type=PythonCallableRule, qualifier="20-type-method")
@dataclass(frozen=True)
class TypeMethodCallableRule(PythonCallableRule):
    @cached_property
    def has_decorator_dispatch(self) -> Callable[[ast.AST, PythonTypeContext], bool]:
        return self.has_decorator

    @property
    def order(self) -> int:
        return 20

    def applies(self, candidate: PythonCallableCandidate, context: PythonTypeContext) -> bool:
        return self.is_class_scope_dispatch(candidate.binding_scope) and self.has_decorator_dispatch(
            candidate.node, context
        )

    def classify(self, candidate: PythonCallableCandidate) -> SourceCallableKind:
        return SourceCallableKind.TYPE_METHOD

    @singledispatchmethod
    def has_decorator(self, node: ast.AST, context: PythonTypeContext) -> bool:
        return False

    @has_decorator.register
    def function_has_decorator(self, node: ast.FunctionDef, context: PythonTypeContext) -> bool:
        return any(
            context.canonical_reference(ast.unparse(item)) is PythonLibrarySymbol.BUILTIN_CLASS_METHOD
            for item in node.decorator_list
        )

    @has_decorator.register
    def async_function_has_decorator(self, node: ast.AsyncFunctionDef, context: PythonTypeContext) -> bool:
        return any(
            context.canonical_reference(ast.unparse(item)) is PythonLibrarySymbol.BUILTIN_CLASS_METHOD
            for item in node.decorator_list
        )
