import functools
from example_external import example_unknown


class ExampleLocal:
    functools = example_unknown
    functools.cached_property = example_unknown


class ExampleProperties:
    @functools.cached_property
    def example_value(self) -> str:
        return "example"
