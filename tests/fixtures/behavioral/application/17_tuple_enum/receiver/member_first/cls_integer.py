from enum import Enum


class ExampleValues(Enum):
    EXAMPLE: int = 1
    @classmethod
    def example(cls) -> None:
        cls.EXAMPLE = 2
        cls.EXAMPLE = 3
