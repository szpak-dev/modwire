from enum import Enum
from typing import Literal
class ExampleEnum(Enum):
    _ignore_ = 'EXAMPLE_IGNORED'
    EXAMPLE_IGNORED = 0
    EXAMPLE_DUP = 1
    EXAMPLE_DUP = 2
    EXAMPLE_REAL = 3
class ExampleOrdinary:
    EXAMPLE_REAL = 3
class ExampleFields:
    example_partial: Literal[ExampleOrdinary.EXAMPLE_REAL, ExampleEnum.EXAMPLE_IGNORED, ExampleEnum.EXAMPLE_DUP, ExampleEnum.EXAMPLE_REAL]
