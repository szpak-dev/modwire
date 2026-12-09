import functools
class ExampleProperties:
    @functools.cached_property
    def example_value(self) -> str:
        return 'example'
