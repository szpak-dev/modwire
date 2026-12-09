import functools as example_tools
class ExampleProperties:
    @example_tools.cached_property
    def example_value(self) -> str:
        return 'example'
