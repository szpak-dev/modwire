from dataclasses import dataclass

from wireup import injectable

from ......shared.code.models.declarations.source_member_relation_kind import SourceMemberRelationKind
from ..library_symbol import PythonLibrarySymbol
from .resolved import PythonResolvedAccessor
from .rule import PythonAccessorRule


@injectable(as_type=PythonAccessorRule, qualifier="20-cached-property")
@dataclass(frozen=True)
class CachedPropertyAccessorRule(PythonAccessorRule):
    @property
    def order(self) -> int:
        return 20

    def applies(self, symbols: tuple[PythonLibrarySymbol, ...]) -> bool:
        return symbols == (PythonLibrarySymbol.CACHED_PROPERTY,)

    def read(self, symbols: tuple[PythonLibrarySymbol, ...]) -> PythonResolvedAccessor:
        return PythonResolvedAccessor(relation_kind=SourceMemberRelationKind.GETTER_OF)
