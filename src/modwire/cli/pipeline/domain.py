from abc import ABC, abstractmethod
from pathlib import Path

from ...extraction.extractors.models.extraction_request import ExtractionRequest
from ...extraction.extractors.models.extractor_runtime import ExtractorRuntime
from ...shared.code.models.sources.file_id import FileId
from ...shared.code.models.sources.scan_policy import ScanPolicy
from ...shared.code.models.sources.source_extraction import SourceExtraction
from ...shared.code.models.sources.source_file import SourceFile
from .models.report_pipeline_context import ReportPipelineContext
from .models.source_observation import SourceObservation


class FileSelection(ABC):
    @abstractmethod
    def accepts(self, path: Path) -> bool: ...


class ReportPipelineStep(ABC):
    @abstractmethod
    def should_process(self, context: ReportPipelineContext) -> bool: ...

    @abstractmethod
    def process(self, context: ReportPipelineContext) -> ReportPipelineContext: ...


class SourceReader(ABC):
    @abstractmethod
    def ensure_available(self, runtime: ExtractorRuntime) -> None:
        raise NotImplementedError

    @abstractmethod
    def has_source_files(self, request: ExtractionRequest, policy: ScanPolicy) -> bool:
        raise NotImplementedError

    @abstractmethod
    def observe(self, request: ExtractionRequest, policy: ScanPolicy) -> SourceObservation:
        raise NotImplementedError

    @abstractmethod
    def validate_observation(self, observation: SourceObservation) -> None:
        raise NotImplementedError

    @abstractmethod
    def extract_entries(
        self, observation: SourceObservation, source_ids: tuple[FileId, ...]
    ) -> dict[FileId, SourceFile]:
        raise NotImplementedError

    @abstractmethod
    def extract_source(self, request: ExtractionRequest, policy: ScanPolicy) -> SourceExtraction:
        raise NotImplementedError
