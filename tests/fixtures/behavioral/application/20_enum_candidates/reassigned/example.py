from enum import Enum, member
class ExampleValues(Enum):
    _ignore_ = ["ExampleNested"]
    _ignore_ = []
    @member
    class ExampleNested:
        pass
