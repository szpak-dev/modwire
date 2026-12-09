from example_external import example_unknown
import functools
functools = example_unknown
class ExampleProperties:
    example_sibling: int = 1
    @functools.cached_property
    def example_value(self) -> str:
        return 'example'
class ExampleEmpty:
    pass
