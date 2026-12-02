from ....shared.failures.models.modwire_error_code import ModwireErrorCode
from .cache_error import CacheError
from .cache_violation import CacheViolation


class CacheValidationError(CacheError):
    """Expected failure reported by Modwire.

    :ivar subject: Value or identity that violates the reported invariant.
    :ivar violation: Typed invariant identifying the failure.
    """

    code = ModwireErrorCode.CACHE_VALIDATION

    def __init__(self, violation: CacheViolation, subject: str) -> None:
        self.violation = violation
        self.subject = subject
        super().__init__(f"Cache contract violates {violation}: {subject}.")
