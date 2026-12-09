import functools


def example_decorator(example_method):
    return example_method


example_alias, = [example_module for example_module in [functools]]
example_alias.cached_property = example_decorator


class ExampleProperties:
    example_sibling: int = 1

    @functools.cached_property
    def example_value(self) -> str:
        return "example"
