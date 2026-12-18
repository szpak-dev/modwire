from enum import Enum


class ExampleValues(Enum):
    EXAMPLE: int = 1
    def example(self) -> None:
        self.EXAMPLE = 2
        self.EXAMPLE = 3
