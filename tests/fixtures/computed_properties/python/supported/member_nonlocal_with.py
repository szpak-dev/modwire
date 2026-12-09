import functools


def example_outer(example_context):
    with example_context as functools:

        def example_inner():
            nonlocal functools
            functools.cached_property = None

        return example_inner


class ExampleProperties:
    @functools.cached_property
    def example_value(self) -> str:
        return "example"
