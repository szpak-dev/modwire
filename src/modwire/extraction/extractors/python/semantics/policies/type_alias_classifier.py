import ast
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property, singledispatchmethod

from wireup import injectable

from ....models.extractor_invariant_error import ExtractorInvariantError
from ....models.extractor_invariant_violation import ExtractorInvariantViolation
from ...observations.value_candidate import PythonValueCandidate
from ..library_symbol import PythonLibrarySymbol
from ..type_context import PythonTypeContext
from .source_type_reader import PythonSourceTypeReader


class PythonTypeAliasClassifier(ABC):
    @abstractmethod
    def is_alias(self, candidate: PythonValueCandidate, context: PythonTypeContext) -> bool:
        raise NotImplementedError


@injectable(as_type=PythonTypeAliasClassifier)
@dataclass(frozen=True)
class SyntaxTypeAliasClassifier(PythonTypeAliasClassifier):
    types: PythonSourceTypeReader

    @cached_property
    def statement_is_alias_dispatch(self) -> Callable[[ast.stmt, PythonTypeContext], bool]:
        return self.statement_is_alias

    def is_alias(self, candidate: PythonValueCandidate, context: PythonTypeContext) -> bool:
        return self.statement_is_alias_dispatch(candidate.statement, context)

    @singledispatchmethod
    def statement_is_alias(self, statement: ast.stmt, context: PythonTypeContext) -> bool:
        raise ExtractorInvariantError(ExtractorInvariantViolation.UNSUPPORTED_VALUE_STATEMENT, type(statement).__name__)

    @statement_is_alias.register
    def assignment_is_alias(self, statement: ast.Assign, context: PythonTypeContext) -> bool:
        return False

    @statement_is_alias.register
    def authored_alias(self, statement: ast.TypeAlias, context: PythonTypeContext) -> bool:
        return True

    @statement_is_alias.register
    def annotated_assignment_is_alias(self, statement: ast.AnnAssign, context: PythonTypeContext) -> bool:
        return self.types.library_symbol(statement.annotation, context) in (
            PythonLibrarySymbol.TYPING_ALIAS,
            PythonLibrarySymbol.EXTENSIONS_ALIAS,
        )
