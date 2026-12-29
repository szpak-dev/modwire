import ast
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class PythonTraversalContext:
    binding_scope: ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda
    qualified_name: str
    visit: Callable[[ast.AST, int, "PythonTraversalContext"], None]
    observe_unresolved_binding: Callable[[ast.expr_context, str, "PythonTraversalContext"], None]

    def enter_scope(
        self, scope: ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda, qualified_name: str
    ) -> "PythonTraversalContext":
        return PythonTraversalContext(scope, qualified_name, self.visit, self.observe_unresolved_binding)
