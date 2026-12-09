import functools

functools.cached_property: object


class ExampleProperties:
    @functools.cached_property
    def example_value(self) -> str:
        return "example"
