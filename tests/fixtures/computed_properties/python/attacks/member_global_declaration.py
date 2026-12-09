from functools import cached_property


class ExampleRebinding:
    global cached_property

    def cached_property(example_method):
        return example_method


class ExampleProperties:
    example_sibling: int = 1

    @cached_property
    def example_value(self) -> str:
        return "example"
