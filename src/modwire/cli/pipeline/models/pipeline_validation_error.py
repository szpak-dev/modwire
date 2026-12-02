from ....shared.failures.models.modwire_error_code import ModwireErrorCode
from .pipeline_error import PipelineError
from .pipeline_violation import PipelineViolation


class PipelineValidationError(PipelineError):
    """Expected failure reported by Modwire.

    :ivar subject: Value or identity that violates the reported invariant.
    :ivar violation: Typed invariant identifying the failure.
    """

    code = ModwireErrorCode.PIPELINE_VALIDATION

    def __init__(self, violation: PipelineViolation, subject: str) -> None:
        self.violation = violation
        self.subject = subject
        super().__init__(f"Pipeline contract violates {violation}: {subject}.")
