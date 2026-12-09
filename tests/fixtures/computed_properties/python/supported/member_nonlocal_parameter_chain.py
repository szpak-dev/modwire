import functools


def example_outer(functools):
    def example_middle():
        nonlocal functools
        functools = functools

        def example_inner():
            nonlocal functools
            functools.cached_property = None

        return example_inner

    return example_middle


class ExampleProperties:
    @functools.cached_property
    def example_value(self) -> str:
        return "example"
