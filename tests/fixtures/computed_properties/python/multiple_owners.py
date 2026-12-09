from example_external import example_unknown

class ExampleFirst:
    @example_unknown
    def example_first(self) -> str:
        return "example"

    @example_unknown
    def example_second(self) -> str:
        return "example"

class ExampleSecond:
    @example_unknown
    def example_first(self) -> str:
        return "example"

class ExampleEmpty:
    pass
