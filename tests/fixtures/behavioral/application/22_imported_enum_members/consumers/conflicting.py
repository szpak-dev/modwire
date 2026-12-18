from example_provider import ExampleMode
from typing import Literal
from example_other import ExampleMode
class ExampleFields:
    example_field: Literal[ExampleMode.EXAMPLE_FIRST, ExampleMode.EXAMPLE_LAST]
