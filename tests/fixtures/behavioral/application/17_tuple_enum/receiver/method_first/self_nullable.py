from enum import Enum


class ExampleValues(Enum):
    def example(self) -> None:
        self.EXAMPLE = 2
        self.EXAMPLE = 3
    EXAMPLE: str | None = None
