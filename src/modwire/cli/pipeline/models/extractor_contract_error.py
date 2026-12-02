from ....extraction.extractors.models.extractor_error import ExtractorError
from ....shared.code.models.sources.file_id import FileId
from ....shared.failures.models.modwire_error_code import ModwireErrorCode
from .extractor_contract_violation import ExtractorContractViolation


class ExtractorContractError(ExtractorError):
    """Report extractor output that violates the registered runtime contract.

    :ivar diagnostic: Diagnostic text reported by the extractor or parser.
    :ivar duplicate_source_ids: Source identities emitted more than once.
    :ivar language: Source language being processed.
    :ivar missing_source_ids: Expected source identities absent from extractor output.
    :ivar unexpected_source_ids: Source identities outside the requested source set.
    :ivar violation: Typed invariant identifying the failure.
    """

    code = ModwireErrorCode.EXTRACTOR_CONTRACT

    def __init__(
        self,
        language: str,
        violation: ExtractorContractViolation,
        missing_source_ids: tuple[FileId, ...],
        unexpected_source_ids: tuple[FileId, ...],
        duplicate_source_ids: tuple[FileId, ...],
        diagnostic: str,
    ) -> None:
        self.language = language
        self.violation = violation
        self.missing_source_ids = missing_source_ids
        self.unexpected_source_ids = unexpected_source_ids
        self.duplicate_source_ids = duplicate_source_ids
        self.diagnostic = diagnostic
        super().__init__(
            f"{language} extractor violated its {violation} contract "
            f"(missing={tuple(map(str, missing_source_ids))}, "
            f"unexpected={tuple(map(str, unexpected_source_ids))}, "
            f"duplicate={tuple(map(str, duplicate_source_ids))}, diagnostic={diagnostic!r})."
        )
