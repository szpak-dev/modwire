import ast
from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property, singledispatchmethod

from wireup import injectable

from ......shared.code.models.declarations.declaration_family import DeclarationFamily
from ...observations.class_candidate import PythonClassCandidate
from ..library_symbol import PythonLibrarySymbol
from ..type_context import PythonTypeContext
from .classifier import PythonClassRule


@injectable(as_type=PythonClassRule, qualifier="10-abstract")
@dataclass(frozen=True)
class AbstractClassRule(PythonClassRule):
    @cached_property
    def is_abstract_method_dispatch(self) -> Callable[[ast.stmt, PythonTypeContext], bool]:
        return self.is_abstract_method

    @property
    def order(self) -> int:
        return 10

    def applies(self, candidate: PythonClassCandidate, context: PythonTypeContext) -> bool:
        node = candidate.node
        member_context = PythonTypeContext(context.source, context.catalog, node, frozenset())
        return any(
            context.canonical_reference(ast.unparse(base)) is PythonLibrarySymbol.ABSTRACT_BASE for base in node.bases
        ) or any(self.is_abstract_method_dispatch(statement, member_context) for statement in node.body)

    def classify(self, candidate: PythonClassCandidate) -> DeclarationFamily:
        return DeclarationFamily.ABSTRACT_CLASS

    @singledispatchmethod
    def is_abstract_method(self, statement: ast.stmt, context: PythonTypeContext) -> bool:
        return False

    @is_abstract_method.register
    def function_is_abstract(self, statement: ast.FunctionDef, context: PythonTypeContext) -> bool:
        return any(
            context.canonical_reference(ast.unparse(item)) is PythonLibrarySymbol.ABSTRACT_METHOD
            for item in statement.decorator_list
        )

    @is_abstract_method.register
    def async_function_is_abstract(self, statement: ast.AsyncFunctionDef, context: PythonTypeContext) -> bool:
        return any(
            context.canonical_reference(ast.unparse(item)) is PythonLibrarySymbol.ABSTRACT_METHOD
            for item in statement.decorator_list
        )
