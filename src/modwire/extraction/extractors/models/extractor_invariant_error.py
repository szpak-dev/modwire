from ....shared.failures.models.modwire_error_code import ModwireErrorCode
from .extractor_error import ExtractorError
from .extractor_invariant_violation import ExtractorInvariantViolation


class ExtractorInvariantError(ExtractorError):
    """Expected failure reported by Modwire.

    :ivar subject: Value or identity that violates the reported invariant.
    :ivar violation: Typed invariant identifying the failure.
    """

    code = ModwireErrorCode.EXTRACTOR_INVARIANT

    def __init__(self, violation: ExtractorInvariantViolation, subject: str) -> None:
        self.violation: ExtractorInvariantViolation = violation
        self.subject: str = subject
        super().__init__(f"Extractor invariant violates {violation}: {subject}.")
