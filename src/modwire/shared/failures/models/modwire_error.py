from .modwire_error_code import ModwireErrorCode


class ModwireError(Exception):
    """Base class for every expected failure exposed by Modwire.

    :ivar code: Stable machine-readable category of the expected failure.
    """

    code: ModwireErrorCode = ModwireErrorCode.MODWIRE_ERROR
