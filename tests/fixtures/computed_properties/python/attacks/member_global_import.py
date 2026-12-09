import functools
from example_external import example_unknown


class ExampleAlias:
    global example_module
    import functools as example_module


example_module.cached_property = example_unknown


class ExampleProperties:
    example_sibling: int = 1

    @functools.cached_property
    def example_value(self) -> str:
        return "example"
