import functools
from example_external import example_unknown

example_first = example_unknown
example_second = example_first
example_first = example_second
example_second.cached_property = example_unknown


class ExampleProperties:
    @functools.cached_property
    def example_value(self) -> str:
        return "example"
