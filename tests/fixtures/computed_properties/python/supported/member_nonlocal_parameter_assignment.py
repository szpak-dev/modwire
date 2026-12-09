from functools import cached_property


def example_outer(cached_property):
    def example_inner():
        nonlocal cached_property
        cached_property = None
    return example_inner


class ExampleProperties:
    @cached_property
    def example_value(self) -> str:
        return "example"
