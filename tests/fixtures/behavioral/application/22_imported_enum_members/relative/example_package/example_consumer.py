from .example_provider import ExampleMode as ExampleAlias
from typing import Literal
type ExampleType = Literal[ExampleAlias.EXAMPLE_FIRST]
def example_function(example_arg: Literal[ExampleAlias.EXAMPLE_FIRST]) -> Literal[ExampleAlias.EXAMPLE_FIRST]: ...
class ExampleFields[ExampleT: Literal[ExampleAlias.EXAMPLE_FIRST]](ExampleBase[Literal[ExampleAlias.EXAMPLE_FIRST]]):
    example_field: 'Literal[ExampleAlias.EXAMPLE_FIRST]'
    def example_method(self, example_arg: Literal[ExampleAlias.EXAMPLE_FIRST]) -> Literal[ExampleAlias.EXAMPLE_FIRST]: ...
