from functools import cached_property
from example_external import example_unknown
class ExampleProperties:
    @property
    def example_value(self) -> str:
        return 'example'
    example_value = example_unknown
    @example_value.deleter
    def example_value(self, value: str) -> None:
        pass
