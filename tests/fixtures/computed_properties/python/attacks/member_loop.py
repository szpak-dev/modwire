import functools
from example_external import example_unknown

for functools.cached_property in example_unknown:
    pass


class ExampleProperties:
    example_sibling: int = 1

    @functools.cached_property
    def example_value(self) -> str:
        return "example"


class ExampleEmpty:
    pass
