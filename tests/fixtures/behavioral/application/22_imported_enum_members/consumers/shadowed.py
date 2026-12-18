from example_provider import ExampleMode
from typing import Literal
class ExampleMode: pass
class ExampleFields:
    example_field: Literal[ExampleMode.EXAMPLE_FIRST, ExampleMode.EXAMPLE_LAST]
