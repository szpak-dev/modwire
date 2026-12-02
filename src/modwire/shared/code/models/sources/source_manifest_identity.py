from pydantic import Field

from ....values.models.value_model import ValueModel
from .digest_algorithm import DigestAlgorithm


class SourceManifestIdentity(ValueModel):
    """Canonical identity of one observed source manifest."""

    digest_algorithm: DigestAlgorithm = Field(
        description="Algorithm used to compute the canonical source-manifest digest."
    )
    digest: str = Field(pattern="^[0-9a-f]{64}$", description="Lowercase hexadecimal digest of the canonical content.")
