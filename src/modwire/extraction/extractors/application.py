from collections.abc import Hashable, Mapping
from dataclasses import dataclass

from wireup import injectable

from ...shared.code.contracts.package_version import PackageVersion
from ...shared.code.models.maps.code_map import CodeMap
from ...shared.code.models.maps.code_map_producer import CodeMapProducer
from ...shared.code.models.maps.queryable_code_map import QueryableCodeMap
from ...shared.code.models.sources.file_id import FileId
from ...shared.code.models.sources.source_extraction import SourceExtraction
from ..dependency.application import DependencyApplication
from .domain import SourceExtractor, SourceParser
from .models.extraction_request import ExtractionRequest
from .models.parsed_source_file import ParsedSourceFile
from .models.unsupported_language_error import UnsupportedLanguageError
from .models.unsupported_parser_error import UnsupportedParserError


@injectable
@dataclass(frozen=True)
class ExtractorsApplication:
    extractors: Mapping[Hashable, SourceExtractor]
    dependency: DependencyApplication
    parsers: Mapping[Hashable, SourceParser]
    version: PackageVersion

    def supported_languages(self) -> tuple[str, ...]:
        return tuple(
            item.runtime.descriptor.language
            for item in sorted(self.extractors.values(), key=lambda item: item.runtime.order)
        )

    def request(self, language: str, root: str) -> ExtractionRequest:
        if language not in self.extractors:
            raise UnsupportedLanguageError(language, self.supported_languages())
        extractor = self.extractors[language]
        return ExtractionRequest(root=root, strategy=extractor)

    def generate_map(self, request: ExtractionRequest, extraction: SourceExtraction) -> CodeMap:
        language = request.runtime.descriptor.language
        identities = request.strategy.import_identities(extraction.files)
        qualified = request.strategy.qualified_type_targets(extraction.files)
        files = self.dependency.resolve(extraction.files, identities, qualified)
        resolved = extraction.model_copy(update={"files": files})
        producer = CodeMapProducer(
            modwire_version=self.version.version(),
            extractor=request.runtime.descriptor,
            capabilities=request.runtime.capabilities,
            relationship_capabilities=request.runtime.relationship_capabilities,
        )
        return CodeMap.model_construct(
            language=language,
            producer=producer,
            extraction=resolved,
            dependency_graph=self.dependency.build(files),
        ).validate_facts()

    def generate_queryable_map(self, request: ExtractionRequest, extraction: SourceExtraction) -> QueryableCodeMap:
        return QueryableCodeMap.model_construct(code_map=self.generate_map(request, extraction))

    def parse_source(self, language: str, content: str, path: str, root: str, source_id: FileId) -> ParsedSourceFile:
        if language not in self.parsers:
            supported = tuple(sorted(str(item) for item in self.parsers))
            raise UnsupportedParserError(language, supported)
        return self.parsers[language].extract(content, path, root, source_id)
