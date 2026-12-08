from enum import Enum as ExampleEnum, IntEnum, StrEnum, Flag, IntFlag, auto, member, nonmember
from typing import Literal, Tuple


class ExampleValues(ExampleEnum):
    _ignore_ = 'example_ignored'
    example_ignored = 0
    __example_private = 1
    __example_dunder__ = 2
    example_annotation: int
    example_nonmember = nonmember(3)
    example_function = lambda: 4
    EXAMPLE_INT = 5
    EXAMPLE_STRING = 'example'
    EXAMPLE_BOOL = True
    EXAMPLE_AUTO = auto()
    EXAMPLE_FORCED = member(6)


class ExampleIntegers(IntEnum):
    EXAMPLE_VALUE = 1


class ExampleStrings(StrEnum):
    EXAMPLE_VALUE = 'example'


class ExampleFlags(Flag):
    EXAMPLE_VALUE = 1


class ExampleIntegerFlags(IntFlag):
    EXAMPLE_VALUE = 1


class ExampleOrdinary:
    EXAMPLE_INT = 5
    EXAMPLE_STRING = 'example'


def example_tuples(
    example_empty: tuple[()],
    example_fixed: tuple[int, str],
    example_repeated: tuple[int, ...],
    example_nested: tuple[tuple[str, ...], tuple[int, str]],
    example_alias: Tuple[str, ...],
    example_unsupported: tuple[Literal['example'], ...],
):
    pass
