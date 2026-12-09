import functools
from example_external import example_unknown

functools.example_other = example_unknown


class ExampleProperties:
    @functools.cached_property
    def example_value(self) -> str:
        return "example"
