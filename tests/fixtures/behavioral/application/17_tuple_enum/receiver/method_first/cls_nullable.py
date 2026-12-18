from enum import Enum


class ExampleValues(Enum):
    @classmethod
    def example(cls) -> None:
        cls.EXAMPLE = 2
        cls.EXAMPLE = 3
    EXAMPLE: str | None = None
