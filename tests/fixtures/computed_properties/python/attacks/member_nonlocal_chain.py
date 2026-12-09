import functools


def example_decorator(example_method):
    return example_method


def example_outer():
    example_alias = functools

    def example_middle():
        nonlocal example_alias
        example_alias = example_alias

        def example_inner():
            nonlocal example_alias
            example_alias.cached_property = example_decorator

        example_inner()

    example_middle()


example_outer()


class ExampleProperties:
    example_sibling: int = 1

    @functools.cached_property
    def example_value(self) -> str:
        return "example"
