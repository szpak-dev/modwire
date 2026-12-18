from enum import Enum, member
class ExampleValues(Enum):
    _ignore_ = ["ExampleNested"]
    _ignore_.clear()
    @member
    class ExampleNested:
        pass
