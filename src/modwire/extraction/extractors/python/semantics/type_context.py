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
        parameters = self.declared_parameters(node)
        names = frozenset(self.parameter_name(parameter) for parameter in parameters)
        return PythonTypeContext(self.source, self.catalog, self.binding_scope, self.type_parameter_names | names)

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
        if name in self.type_parameter_names:
            return PythonLibrarySymbol.UNRECOGNIZED
        scope = self.binding_scope
        while True:
            if any(self.parameter_name(parameter) == name for parameter in self.declared_parameters(scope)):
                return PythonLibrarySymbol.UNRECOGNIZED
            if scope not in self.catalog.binding_scopes:
                break
            scope = self.catalog.binding_scopes[scope]
        return self.catalog.library_symbol(reference, self.binding_scope)
