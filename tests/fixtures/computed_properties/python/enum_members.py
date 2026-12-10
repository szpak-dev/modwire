from enum import Enum as ExampleEnum, member as example_member, nonmember as example_nonmember
from example_external import example_unknown


class ExampleValues(ExampleEnum):
    EXAMPLE_SIBLING = 1
    _ignore_ = ['ExampleIgnored']

    @example_member
    def example_sync(self):
        pass

    @example_member
    async def example_async(self):
        pass

    @example_member
    class ExampleNested:
        pass

    class ExampleImplicit:
        pass

    @example_unknown
    class ExampleWrapped:
        pass

    @example_nonmember
    class ExampleExcluded:
        pass

    @example_member
    class ExampleIgnored:
        pass


class ExampleOrdinary:
    class ExampleNested:
        pass


class ExampleEmpty(ExampleEnum):
    pass
