import functools
from example_external import example_unknown

example_module = example_unknown
example_module = example_module.example_other
example_module.cached_property = example_unknown


class ExampleProperties:
    @functools.cached_property
    def example_value(self) -> str:
        return "example"
