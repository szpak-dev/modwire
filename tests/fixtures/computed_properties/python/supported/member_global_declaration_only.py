import functools


class ExampleProperties:
    global functools
    @functools.cached_property
    def example_value(self) -> str:
        return "example"
