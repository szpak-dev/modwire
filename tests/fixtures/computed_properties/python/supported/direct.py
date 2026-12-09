from functools import cached_property
class ExampleProperties:
    @cached_property
    def example_value(self) -> str:
        return 'example'
