from ....shared.failures.models.modwire_error_code import ModwireErrorCode
from .pipeline_error import PipelineError
from .pipeline_violation import PipelineViolation


class ConfigurationLoadError(PipelineError):
    """Report an architecture-configuration resource that cannot be loaded.

    :ivar subject: Value or identity that violates the reported invariant.
    :ivar violation: Typed invariant identifying the failure.
    """

    code = ModwireErrorCode.CONFIGURATION_LOAD

    def __init__(self, violation: PipelineViolation, subject: str) -> None:
        self.violation = violation
        self.subject = subject
        super().__init__(f"Configuration load violates {violation}: {subject}.")
