import functools
from example_external import example_unknown

with example_unknown as functools.cached_property:
    pass


class ExampleProperties:
    example_sibling: int = 1

    @functools.cached_property
    def example_value(self) -> str:
        return "example"


class ExampleEmpty:
    pass
