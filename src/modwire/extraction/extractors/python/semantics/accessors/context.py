import ast
from dataclasses import dataclass

from ......shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ...observations.property_candidate import PythonPropertyCandidate
from ..type_context import PythonTypeContext


@dataclass(frozen=True)
class PythonAccessorContext:
    candidate: PythonPropertyCandidate
    types: PythonTypeContext
    active_properties: dict[tuple[ast.AST, str], DeclarationIdentity]
