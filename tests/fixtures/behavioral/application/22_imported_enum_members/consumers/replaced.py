import example_provider as example_module
import example_provider as example_alias
import example_other
from typing import Literal
example_module.ExampleMode = ExampleOther
class ExampleFields:
    example_field: Literal[example_module.ExampleMode.EXAMPLE_FIRST, example_other.ExampleMode.EXAMPLE_FIRST]
