import hashlib
from typing import Self

from pydantic import Field, model_validator

from ....shared.code.models.sources.digest_algorithm import DigestAlgorithm
from ....shared.values.models.value_model import ValueModel
from .implementation_manifest_validation_error import ImplementationManifestValidationError
from .implementation_manifest_violation import ImplementationManifestViolation
from .manifest_format import ManifestFormat


class ImplementationManifestDocument(ValueModel):
    format: ManifestFormat = Field(description="Serialization format of the manifest document.")
    payload: str = Field(min_length=1, description="Serialized manifest content.")
    algorithm: DigestAlgorithm = Field(description="Digest algorithm applied to the canonical document.")
    digest: str = Field(pattern="^[0-9a-f]{64}$", description="Lowercase hexadecimal digest of the canonical content.")

    def verify_digest(self) -> bool:
        """Return whether the payload matches the declared digest."""

        return hashlib.sha256(self.payload.encode("utf-8")).hexdigest() == self.digest

    @model_validator(mode="after")
    def validate_digest(self) -> Self:
        """Validate that the document digest covers its exact serialized payload."""

        if not self.verify_digest():
            raise ImplementationManifestValidationError(
                ImplementationManifestViolation.INVALID_DOCUMENT_DIGEST, self.digest
            )
        return self
