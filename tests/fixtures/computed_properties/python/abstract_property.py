from abc import abstractmethod
from builtins import property as example_property

class ExampleProperties:
    @example_property
    @abstractmethod
    def example_value(self) -> str:
        pass
