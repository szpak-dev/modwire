import functools
from example_external import example_unknown

example_module = functools
example_module.cached_property = example_unknown
example_module = example_unknown


class ExampleProperties:
    example_sibling: int = 1

    @functools.cached_property
    def example_value(self) -> str:
        return "example"
