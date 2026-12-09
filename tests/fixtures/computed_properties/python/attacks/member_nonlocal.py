import functools
from example_external import example_unknown


def example_change() -> None:
    example_module = functools

    class ExampleMutation:
        nonlocal example_module
        example_module.cached_property = example_unknown


example_change()


class ExampleProperties:
    example_sibling: int = 1

    @functools.cached_property
    def example_value(self) -> str:
        return "example"
