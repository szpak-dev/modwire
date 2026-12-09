from typing import Literal

from pydantic import Field

from ....shared.code.models.sources.digest_algorithm import DigestAlgorithm
from ....shared.values.models.value_model import ValueModel


class FileObservationIdentity(ValueModel):
    """Versioned content identity for a language-independent file observation."""

    schema_version: Literal["modwire.file-observation.v1"] = Field(
        description="Schema defining the canonical file-observation identity payload."
    )
    digest_algorithm: Literal[DigestAlgorithm.SHA256] = Field(description="Algorithm used for the observation digest.")
    digest: str = Field(
        pattern="^[0-9a-f]{64}$", description="Digest of the schema, policy, coverage and file entries."
    )
