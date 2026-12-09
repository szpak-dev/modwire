import functools
from example_external import example_unknown

example_first = functools
example_second: object = example_first
example_third = example_second
del example_third.cached_property
example_first = example_unknown


class ExampleProperties:
    example_sibling: int = 1

    @functools.cached_property
    def example_value(self) -> str:
        return "example"
