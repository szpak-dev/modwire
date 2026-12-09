from abc import ABC, abstractmethod

from ..library_symbol import PythonLibrarySymbol
from .ordinary import PythonOrdinaryMethod
from .resolved import PythonResolvedAccessor
from .unresolved import PythonUnresolvedAccessor


class PythonAccessorRule(ABC):
    @property
    @abstractmethod
    def order(self) -> int:
        raise NotImplementedError

    @abstractmethod
    def applies(self, symbols: tuple[PythonLibrarySymbol, ...]) -> bool:
        raise NotImplementedError

    @abstractmethod
    def read(
        self, symbols: tuple[PythonLibrarySymbol, ...]
    ) -> PythonOrdinaryMethod | PythonResolvedAccessor | PythonUnresolvedAccessor:
        raise NotImplementedError
