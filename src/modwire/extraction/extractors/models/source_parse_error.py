from ....shared.failures.models.modwire_error_code import ModwireErrorCode
from .extractor_error import ExtractorError


class SourceParseError(ExtractorError):
    """Report source text rejected by an extractor's parser.

    :ivar column: Column reported by the source parser.
    :ivar diagnostic: Diagnostic text reported by the extractor or parser.
    :ivar language: Source language being processed.
    :ivar line: Line reported by the source parser.
    :ivar path: Path involved in the failure.
    """

    code = ModwireErrorCode.SOURCE_PARSE

    def __init__(
        self,
        language: str,
        path: str,
        line: int,
        column: int,
        diagnostic: str,
    ) -> None:
        self.language: str = language
        self.path: str = path
        self.line: int = line
        self.column: int = column
        self.diagnostic: str = diagnostic
        super().__init__(f"Could not parse {language} source {path}:{line}:{column}: {diagnostic}")
