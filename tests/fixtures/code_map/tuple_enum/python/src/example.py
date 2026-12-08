from enum import Enum
from typing import Literal


class ExampleValues(Enum):
    EXAMPLE_NONE = None
    EXAMPLE_STRING: str | None = 'example'
    EXAMPLE_INTEGER = 1


class ExampleOrdinary:
    example_value: str | None = None


def example_empty() -> tuple[()]:
    pass


def example_fixed() -> tuple[int, str]:
    pass


def example_repeated() -> tuple[int, ...]:
    pass


def example_nested() -> tuple[tuple[str, ...], tuple[int, str]]:
    pass


def example_unsupported() -> tuple[int, Literal['example']]:
    pass
