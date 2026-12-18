from enum import Enum
from typing import Literal
from pydantic import Field
class ExampleMode(Enum):
    EXAMPLE_FIRST = 1
    EXAMPLE_SECOND = 2
class ExampleFields:
    example_default: Literal[ExampleMode.EXAMPLE_FIRST] = Field(default=ExampleMode.EXAMPLE_SECOND)
class ExampleShadow[ExampleMode]:
    example_shadow: Literal[ExampleMode.EXAMPLE_FIRST]
