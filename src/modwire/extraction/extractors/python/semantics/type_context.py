import ast
from dataclasses import dataclass
from functools import singledispatchmethod

from ...models.extractor_invariant_error import ExtractorInvariantError
from ...models.extractor_invariant_violation import ExtractorInvariantViolation
from ..observations.source_context import PythonSourceContext
from .catalog import PythonSemanticCatalog
from .library_symbol import PythonLibrarySymbol


@dataclass(frozen=True)
class PythonTypeContext:
    source: PythonSourceContext
    catalog: PythonSemanticCatalog
    binding_scope: ast.AST
    type_parameter_names: frozenset[str]

    def for_declaration(self, node: ast.AST) -> "PythonTypeContext":
        names = self.declaration_names(node)
        if not names or names.issubset(self.type_parameter_names):
            return self
        return PythonTypeContext(self.source, self.catalog, self.binding_scope, self.type_parameter_names | names)

    def declaration_names(self, node: ast.AST) -> frozenset[str]:
        if node not in self.catalog.generic_names:
            self.catalog.generic_names[node] = frozenset(
                self.parameter_name(parameter) for parameter in self.declared_parameters(node)
            )
        return self.catalog.generic_names[node]

    def visible_names(self) -> frozenset[str]:
        scopes: list[ast.AST] = []
        scope = self.binding_scope
        names: frozenset[str] = frozenset()
        while scope not in self.catalog.visible_generic_names:
            scopes.append(scope)
            if scope not in self.catalog.binding_scopes:
                break
            scope = self.catalog.binding_scopes[scope]
        else:
            names = self.catalog.visible_generic_names[scope]
        for scope in reversed(scopes):
            names = names | self.declaration_names(scope)
            self.catalog.visible_generic_names[scope] = names
        return names

    @singledispatchmethod
    def declared_parameters(self, node: ast.AST) -> tuple[ast.type_param, ...]:
        raise ExtractorInvariantError(ExtractorInvariantViolation.UNCLASSIFIED_GENERIC_DECLARATION, self.source.path)

    @declared_parameters.register(ast.ClassDef)
    @declared_parameters.register(ast.FunctionDef)
    @declared_parameters.register(ast.AsyncFunctionDef)
    @declared_parameters.register(ast.TypeAlias)
    def generic_parameters(
        self,
        node: ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef | ast.TypeAlias,
    ) -> tuple[ast.type_param, ...]:
        return tuple(node.type_params)

    @declared_parameters.register(ast.Module)
    @declared_parameters.register(ast.Lambda)
    @declared_parameters.register(ast.Assign)
    @declared_parameters.register(ast.AnnAssign)
    def nongeneric_parameters(
        self, node: ast.Module | ast.Lambda | ast.Assign | ast.AnnAssign
    ) -> tuple[ast.type_param, ...]:
        return ()

    @singledispatchmethod
    def parameter_name(self, parameter: ast.type_param) -> str:
        raise ExtractorInvariantError(ExtractorInvariantViolation.UNCLASSIFIED_TYPE_PARAMETER, self.source.path)

    @parameter_name.register(ast.TypeVar)
    @parameter_name.register(ast.TypeVarTuple)
    @parameter_name.register(ast.ParamSpec)
    def declared_parameter_name(self, parameter: ast.TypeVar | ast.TypeVarTuple | ast.ParamSpec) -> str:
        return parameter.name

    def canonical_reference(self, reference: str) -> PythonLibrarySymbol:
        name = reference.split(".", 1)[0]
        if name in self.type_parameter_names or name in self.visible_names():
            return PythonLibrarySymbol.UNRECOGNIZED
        return self.catalog.library_symbol(reference, self.binding_scope)
