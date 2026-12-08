from dataclasses import dataclass

from wireup import injectable

from ......shared.code.models.declarations.source_unresolved_reason import SourceUnresolvedReason
from ..library_symbol import PythonLibrarySymbol
from .rule import PythonAccessorRule
from .unresolved import PythonUnresolvedAccessor


@injectable(as_type=PythonAccessorRule, qualifier="90-unresolved-accessor")
@dataclass(frozen=True)
class UnresolvedAccessorRule(PythonAccessorRule):
    @property
    def order(self) -> int:
        return 90

    def applies(self, symbols: tuple[PythonLibrarySymbol, ...]) -> bool:
        return True

    def read(self, symbols: tuple[PythonLibrarySymbol, ...]) -> PythonUnresolvedAccessor:
        return PythonUnresolvedAccessor(reason=SourceUnresolvedReason.UNOBSERVED)
