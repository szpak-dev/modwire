from enum import Enum, member
class ExampleValues(Enum):
    _ignore_ = ["ExampleNested"]
    @member
    class ExampleNested:
        pass
