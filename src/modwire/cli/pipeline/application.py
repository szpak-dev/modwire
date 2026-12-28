from collections.abc import Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from wireup import injectable

from ...architecture.config.models.architecture_config import ArchitectureConfig
from ...architecture.report.models.report_node import ReportNode
from ...extraction.extractors.models.extraction_request import ExtractionRequest
from ...extraction.extractors.models.parsed_source_file import ParsedSourceFile
from ...shared.code.models.sources.file_id import FileId
from ...shared.code.models.sources.scan_policy import ScanPolicy
from ...shared.code.models.sources.source_extraction import SourceExtraction
from ...shared.code.models.sources.source_manifest_identity import SourceManifestIdentity
from .domain import ReportPipelineStep, SourceReader
from .models.command_request import CommandRequest
from .models.extractor_command_input import ExtractorCommandInput
from .models.file_observation import FileObservation
from .models.report_pipeline_context import ReportPipelineContext
from .models.source_observation import SourceObservation
from .services.command_line import CommandLine
from .services.configuration_loader import ConfigurationLoader
from .services.extractor_command import ExtractorCommand
from .services.file_observer import FileObserver
from .transport.indexed_source_writer import IndexedSourceWriter


@injectable()
@dataclass(frozen=True)
class PipelineApplication:
    steps: Mapping[Hashable, ReportPipelineStep]
    commands: CommandLine
    configuration: ConfigurationLoader
    reader: SourceReader
    extractor_command: ExtractorCommand
    file_observer: FileObserver

    def parse(self, argv: Sequence[str]) -> CommandRequest:
        return self.commands.parse(argv)

    def load_configuration(self, dot_dir: Path) -> ArchitectureConfig:
        return self.configuration.load(dot_dir)

    def extract(self, request: ExtractionRequest, policy: ScanPolicy) -> SourceExtraction:
        self.reader.ensure_available(request.runtime)
        return self.reader.extract_source(request, policy)

    def observe(self, request: ExtractionRequest, policy: ScanPolicy) -> SourceObservation:
        self.reader.ensure_available(request.runtime)
        return self.reader.observe(request, policy)

    def observe_files(self, root: str, policy: ScanPolicy) -> FileObservation:
        return self.file_observer.observe(root, policy)

    def validate_observation(self, observation: SourceObservation) -> None:
        self.reader.validate_observation(observation)

    def source_manifest_identity(self, request: ExtractionRequest, policy: ScanPolicy) -> SourceManifestIdentity:
        return self.observe(request, policy).identity()

    def has_source_files(self, request: ExtractionRequest, policy: ScanPolicy) -> bool:
        self.reader.ensure_available(request.runtime)
        return self.reader.has_source_files(request, policy)

    def read_sources(self, language: str) -> ExtractorCommandInput | None:
        return self.extractor_command.read(language)

    def write_sources(self, document: str) -> int:
        return self.extractor_command.write(document)

    def write_parsed_sources(self, language: str, sources: Iterable[tuple[FileId, ParsedSourceFile]]) -> int:
        writer = IndexedSourceWriter(language)
        for source_id, facts in sources:
            self.write_sources(writer.write(source_id, facts).decode("utf-8"))
        return 0

    def run(self, reports: tuple[ReportNode, ...], *, summary: bool) -> int:
        context = ReportPipelineContext(reports=reports, summary=summary)
        result = self.process(context)
        return int(result.failed)

    def process(self, context: ReportPipelineContext) -> ReportPipelineContext:
        for _, step in sorted(self.steps.items(), key=lambda item: int(str(item[0]).partition("-")[0])):
            if step.should_process(context):
                context = step.process(context)
        return context
