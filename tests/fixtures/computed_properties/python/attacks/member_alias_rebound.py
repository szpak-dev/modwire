import functools
import functools as example_module


def example_decorator(example_method):
    return example_method


example_module.cached_property = example_decorator
example_module = object()


class ExampleProperties:
    example_sibling: int = 1

    @functools.cached_property
    def example_value(self) -> str:
        return "example"
