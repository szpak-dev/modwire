import ast
from dataclasses import dataclass

from .call_observation import PythonCallObservation
from .callable_candidate import PythonCallableCandidate
from .class_candidate import PythonClassCandidate
from .declaration_relation_candidate import PythonDeclarationRelationCandidate
from .export_candidate import PythonExportCandidate
from .import_candidate import PythonImportCandidate
from .inventory_evidence import PythonInventoryEvidence
from .property_candidate import PythonPropertyCandidate
from .value_candidate import PythonValueCandidate


@dataclass(frozen=True)
class PythonSourceObservation:
    classes: tuple[PythonClassCandidate, ...]
    values: tuple[PythonValueCandidate, ...]
    callables: tuple[PythonCallableCandidate, ...]
    calls: tuple[PythonCallObservation, ...]
    imports: tuple[PythonImportCandidate, ...]
    exports: tuple[PythonExportCandidate, ...]
    properties: tuple[PythonPropertyCandidate, ...]
    declaration_relations: tuple[PythonDeclarationRelationCandidate, ...]
    inventory: PythonInventoryEvidence
    unresolved_bindings: dict[ast.AST, set[str]]
    assignment_bindings: dict[tuple[ast.AST, str], tuple[ast.expr, ...]]
    scope_directives: dict[tuple[ast.AST, str], ast.Global | ast.Nonlocal]
    member_mutations: tuple[tuple[ast.Attribute, ast.AST], ...]
