from enum import StrEnum
from typing import Literal as ExampleLiteral


class ExampleFirst(StrEnum):
    EXAMPLE_START = "example_start"
    EXAMPLE_END = "example_end"


class ExampleSecond(StrEnum):
    EXAMPLE_START = "example_start"


class ExampleFields:
    example_single: ExampleLiteral[ExampleFirst.EXAMPLE_END]
    example_many: ExampleLiteral[ExampleSecond.EXAMPLE_START, ExampleFirst.EXAMPLE_START, ExampleSecond.EXAMPLE_START]
    example_partial: list[ExampleLiteral[ExampleFirst.EXAMPLE_END, ExampleFirst.EXAMPLE_MISSING, ExampleSecond.EXAMPLE_START]]
