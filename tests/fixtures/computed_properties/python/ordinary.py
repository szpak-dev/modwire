from abc import abstractmethod
from typing import final

class ExampleOrdinary:
    @staticmethod
    def example_static() -> int:
        return 1

    @classmethod
    def example_class(cls) -> int:
        return 1

    @final
    def example_final(self) -> int:
        return 1

    @abstractmethod
    def example_abstract(self) -> int:
        pass
