from typing import Literal
from example_external import ExampleOther, ExampleMode as ExampleAlias
class ExampleFields:
    example_field: Literal[ExampleAlias.EXAMPLE_FIRST]
