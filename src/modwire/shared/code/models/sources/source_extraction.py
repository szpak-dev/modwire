from typing import Self

from pydantic import Field, model_validator

from ....values.models.value_model import ValueModel
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from .file_id import FileId
from .import_identity import ImportIdentity
from .source_file import SourceFile
from .source_manifest import SourceManifest


class SourceExtraction(ValueModel):
    files: dict[FileId, SourceFile] = Field(description="Extracted source files indexed by canonical file identity.")
    import_identities: dict[ImportIdentity, FileId] = Field(
        description="Lookup from canonical import identities to source file identities."
    )
    manifest: SourceManifest = Field(description="Canonical source inventory for this extraction or observation.")
    files_found: int = Field(description="Number of included source files found by traversal.")
    files_excluded: int = Field(description="Number of encountered source files excluded directly by policy.")
    directories_pruned: int = Field(
        description="Number of directories rejected before descent. Their descendants are unobserved."
    )

    @model_validator(mode="after")
    def validate_document(self) -> Self:
        return self.validate_manifest_sources()

    def validate_manifest_sources(self) -> Self:
        extracted = {str(file_id) for file_id in self.files}
        manifested = {source.source_id for source in self.manifest.sources}
        if extracted != manifested:
            raise CodeValidationError(CodeViolation.SOURCE_SET_MISMATCH, "source extraction")
        if self.files_found != len(self.manifest.sources):
            raise CodeValidationError(CodeViolation.SOURCE_COUNT_MISMATCH, str(self.files_found))
        if any(source_file.file_id != file_id for file_id, source_file in self.files.items()):
            raise CodeValidationError(CodeViolation.SOURCE_FILE_IDENTITY_MISMATCH, "source extraction")
        expected_import_identities = {
            source_file.import_identity: file_id for file_id, source_file in self.files.items()
        }
        if self.import_identities != expected_import_identities:
            raise CodeValidationError(CodeViolation.IMPORT_IDENTITY_INDEX_MISMATCH, "source extraction")
        digests = {source.source_id: source.content_digest for source in self.manifest.sources}
        for source_file in self.files.values():
            digest = digests[str(source_file.file_id)]
            if any(item.declaration_id.content_digest != digest for item in source_file.placement_inventory):
                raise CodeValidationError(CodeViolation.INCONSISTENT_DECLARATION_CAPTURE, str(source_file.file_id))
        return self

    def files_dict(self) -> dict[FileId, SourceFile]:
        return dict(self.files)
