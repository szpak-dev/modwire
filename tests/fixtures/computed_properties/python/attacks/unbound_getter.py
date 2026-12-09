from example_external import example_unknown
class ExampleProperties:
    example_sibling: int = 1
    @property.getter
    def example_value(self) -> str:
        return 'example'
class ExampleEmpty:
    pass
