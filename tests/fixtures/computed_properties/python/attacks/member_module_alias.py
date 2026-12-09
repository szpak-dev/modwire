import functools as example_module
import functools as example_other
from example_external import example_unknown

example_module.cached_property = example_unknown


class ExampleProperties:
    example_sibling: int = 1

    @example_other.cached_property
    def example_value(self) -> str:
        return "example"


class ExampleEmpty:
    pass
