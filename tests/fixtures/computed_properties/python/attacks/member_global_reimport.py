from functools import cached_property


class ExampleRebinding:
    global cached_property
    from example_external import example_decorator as cached_property


class ExampleProperties:
    example_sibling: int = 1

    @cached_property
    def example_value(self) -> str:
        return "example"
