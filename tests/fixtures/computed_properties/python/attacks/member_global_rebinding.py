from functools import cached_property


def example_decorator(example_method):
    return example_method


class ExampleRebinding:
    global cached_property
    cached_property = example_decorator


class ExampleProperties:
    example_sibling: int = 1

    @cached_property
    def example_value(self) -> str:
        return "example"
