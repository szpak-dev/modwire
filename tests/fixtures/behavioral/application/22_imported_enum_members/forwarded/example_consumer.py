from typing import Literal as ExampleLiteral
from example_api import ExamplePublic as ExampleAlias
import example_second as example_module
class ExampleFields:
    example_field: list[ExampleLiteral[ExampleAlias.EXAMPLE_FIRST, ExampleAlias.EXAMPLE_MISSING, example_module.ExampleMode.EXAMPLE_FIRST, example_invalid(), ExampleAlias.EXAMPLE_FIRST]]
