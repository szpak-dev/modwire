import functools


def example_change(functools: object) -> None:
    del functools.cached_property


class ExampleProperties:
    @functools.cached_property
    def example_value(self) -> str:
        return "example"
