from example_external import example_unknown
from functools import cached_property
class ExampleProperties:
    example_sibling: int = 1
    cached_property = example_unknown
    @cached_property
    def example_value(self) -> str:
        return 'example'
class ExampleEmpty:
    pass
