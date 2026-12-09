import functools
from example_external import example_flag, example_unknown

example_module = functools if example_flag else functools.example_other
example_module.cached_property = example_unknown


class ExampleProperties:
    example_sibling: int = 1

    @functools.cached_property
    def example_value(self) -> str:
        return "example"
