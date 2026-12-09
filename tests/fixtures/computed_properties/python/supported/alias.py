from functools import cached_property as example_cached
class ExampleProperties:
    @example_cached
    def example_value(self) -> str:
        return 'example'
