import functools


def example_outer(functools):
    def example_inner():
        nonlocal functools
        functools.cached_property = None
    return example_inner


class ExampleProperties:
    @functools.cached_property
    def example_value(self) -> str:
        return "example"
