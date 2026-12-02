from ....extraction.extractors.models.extractor_error import ExtractorError
from ....shared.failures.models.modwire_error_code import ModwireErrorCode


class ExtractorUnavailableError(ExtractorError):
    """Report a required extractor executable that is unavailable on PATH.

    :ivar executable: Required executable that could not be found or started.
    :ivar language: Source language being processed.
    """

    code = ModwireErrorCode.EXTRACTOR_UNAVAILABLE

    def __init__(self, language: str, executable: str) -> None:
        self.language = language
        self.executable = executable
        super().__init__(f"{language} extractor runtime is not available on PATH: {executable}")
