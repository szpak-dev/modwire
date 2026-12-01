from example_external import ExampleExternal

class ExampleValue:
    example_name: str

    @example_decorator
    def execute(self, example_input: int = 1) -> str:
        return str(example_input)
