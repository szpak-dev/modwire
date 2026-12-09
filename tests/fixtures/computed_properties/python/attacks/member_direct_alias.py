import functools
from example_external import example_unknown

functools.cached_property = example_unknown
from functools import cached_property as example_cached


class ExampleProperties:
    example_sibling: int = 1

    @example_cached
    def example_value(self) -> str:
        return "example"


class ExampleEmpty:
    pass
