from dataclasses import dataclass

from wireup import injectable

from ......shared.code.models.declarations.source_member_relation_kind import SourceMemberRelationKind
from ..library_symbol import PythonLibrarySymbol
from .resolved import PythonResolvedAccessor
from .rule import PythonAccessorRule


@injectable(as_type=PythonAccessorRule, qualifier="10-builtin-property")
@dataclass(frozen=True)
class BuiltinPropertyAccessorRule(PythonAccessorRule):
    @property
    def order(self) -> int:
        return 10

    def applies(self, symbols: tuple[PythonLibrarySymbol, ...]) -> bool:
        return (
            bool(symbols)
            and symbols[0]
            in (
                PythonLibrarySymbol.BUILTIN_PROPERTY,
                PythonLibrarySymbol.PROPERTY_GETTER,
                PythonLibrarySymbol.PROPERTY_SETTER,
            )
            and all(symbol is PythonLibrarySymbol.ABSTRACT_METHOD for symbol in symbols[1:])
        )

    def read(self, symbols: tuple[PythonLibrarySymbol, ...]) -> PythonResolvedAccessor:
        return PythonResolvedAccessor(
            relation_kind=SourceMemberRelationKind.SETTER_OF
            if symbols[0] is PythonLibrarySymbol.PROPERTY_SETTER
            else SourceMemberRelationKind.GETTER_OF
        )
