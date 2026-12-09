import functools


def example_decorator(example_method):
    return example_method


[None for functools.cached_property in (example_decorator,)]


class ExampleProperties:
    example_sibling: int = 1

    @functools.cached_property
    def example_value(self) -> str:
        return "example"
