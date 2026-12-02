from pydantic import Field

from ....extraction.extractors.models.extraction_request import ExtractionRequest
from ....shared.code.models.sources.source_manifest import SourceManifest
from ....shared.code.models.sources.source_manifest_identity import SourceManifestIdentity
from ....shared.values.models.value_model import ValueModel
from .source_entry import SourceEntry


class SourceObservation(ValueModel):
    """Immutable canonical source inventory reusable by identity and cached map operations."""

    request: ExtractionRequest = Field(description="Language and source-root request used to create this observation.")
    entries: tuple[SourceEntry, ...] = Field(description="Immutable source entries captured by the observation.")
    files_found: int = Field(ge=0, description="Number of included source files found by traversal.")
    files_excluded: int = Field(ge=0, description="Number of encountered source files excluded directly by policy.")
    directories_pruned: int = Field(
        ge=0, description="Number of directories rejected before descent. Their descendants are unobserved."
    )
    manifest: SourceManifest = Field(description="Canonical source inventory for this extraction or observation.")

    def identity(self) -> SourceManifestIdentity:
        """Return the canonical public identity of this observed source manifest."""

        return self.manifest.identity()
