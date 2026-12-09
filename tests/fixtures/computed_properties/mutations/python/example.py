from functools import cached_property
from example_external import example_unknown

class ExampleProperties:
    example_sibling: int = 1

    @example_unknown
    def example_cached(self) -> str:
        return "example"

    @property
    def example_value(self) -> int:
        return 1

    @example_value.setter
    def example_value(self, value: int) -> None:
        pass

    @example_unknown
    def example_uncertain(self) -> str:
        return "example"

class ExampleOrdinary:
    def get_example(self) -> int:
        return 1

class ExampleEmpty:
    pass
