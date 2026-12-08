from dataclasses import dataclass

from wireup import injectable

from ..library_symbol import PythonLibrarySymbol
from .ordinary import PythonOrdinaryMethod
from .rule import PythonAccessorRule


@injectable(as_type=PythonAccessorRule, qualifier="30-ordinary-method")
@dataclass(frozen=True)
class OrdinaryMethodAccessorRule(PythonAccessorRule):
    @property
    def order(self) -> int:
        return 30

    def applies(self, symbols: tuple[PythonLibrarySymbol, ...]) -> bool:
        return all(
            symbol
            in (
                PythonLibrarySymbol.ABSTRACT_METHOD,
                PythonLibrarySymbol.BUILTIN_STATIC_METHOD,
                PythonLibrarySymbol.BUILTIN_CLASS_METHOD,
                PythonLibrarySymbol.TYPING_FINAL_DECORATOR,
                PythonLibrarySymbol.EXTENSIONS_FINAL_DECORATOR,
                PythonLibrarySymbol.TYPING_OVERLOAD,
                PythonLibrarySymbol.EXTENSIONS_OVERLOAD,
                PythonLibrarySymbol.ENUM_MEMBER,
                PythonLibrarySymbol.ENUM_NONMEMBER,
            )
            for symbol in symbols
        )

    def read(self, symbols: tuple[PythonLibrarySymbol, ...]) -> PythonOrdinaryMethod:
        return PythonOrdinaryMethod()
