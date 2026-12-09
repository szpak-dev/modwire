import functools

del functools.cached_property


class ExampleProperties:
    example_sibling: int = 1

    @functools.cached_property
    def example_value(self) -> str:
        return "example"


class ExampleEmpty:
    pass
