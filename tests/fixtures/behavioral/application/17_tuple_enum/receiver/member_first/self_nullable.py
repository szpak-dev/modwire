from enum import Enum


class ExampleValues(Enum):
    EXAMPLE: str | None = None
    def example(self) -> None:
        self.EXAMPLE = 2
        self.EXAMPLE = 3
