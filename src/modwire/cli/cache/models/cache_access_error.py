from ....shared.failures.models.modwire_error_code import ModwireErrorCode
from .cache_error import CacheError


class CacheAccessError(CacheError):
    """Report an operating-system failure while accessing persistent cache state.

    :ivar operation: Filesystem operation that failed.
    :ivar path: Path involved in the failure.
    """

    code = ModwireErrorCode.CACHE_ACCESS

    def __init__(self, path: str, operation: str) -> None:
        self.path = path
        self.operation = operation
        super().__init__(f"Could not {operation} cache path: {path}")
