from ....shared.failures.models.modwire_error_code import ModwireErrorCode
from .implementation_manifest_error import ImplementationManifestError
from .implementation_manifest_violation import ImplementationManifestViolation


class ImplementationManifestValidationError(ImplementationManifestError):
    """Report canonical implementation facts that violate the manifest contract.

    :ivar subject: Value or identity that violates the reported invariant.
    :ivar violation: Typed invariant identifying the failure.
    """

    code = ModwireErrorCode.IMPLEMENTATION_MANIFEST_VALIDATION

    def __init__(self, violation: ImplementationManifestViolation, subject: str) -> None:
        self.violation = violation
        self.subject = subject
        super().__init__(f"Implementation manifest violates {violation}: {subject}.")
