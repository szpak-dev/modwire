from enum import Enum


class ExampleValues(Enum):
    EXAMPLE: str | None = None
    @classmethod
    def example(cls) -> None:
        cls.EXAMPLE = 2
        cls.EXAMPLE = 3
