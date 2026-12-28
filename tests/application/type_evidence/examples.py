from pathlib import Path

from modwire.application import (
    CodeMap,
    FileId,
    ModwireApplication,
    ScanPolicy,
    SourceFile,
    SourceFunction,
    SourceTypeNode,
    SourceTypeObservation,
)

from ..base_test import ApplicationTestCase


class ExampleMaps:
    def __init__(self) -> None:
        self.application = ModwireApplication.create()
        self.captures: dict[str, CodeMap] = {}

    def root(self, language: str) -> Path:
        return ApplicationTestCase.repository / "tests/fixtures/type_evidence" / language

    def scan(self, language: str) -> CodeMap:
        if language not in self.captures:
            self.captures[language] = self.application.generate_map(language, self.root(language), ScanPolicy())
        return self.captures[language]

    def source(self, language: str, path: str) -> SourceFile:
        return self.scan(language).extraction.files[FileId(path)]

    def function(self, language: str) -> SourceFunction:
        return next(
            function
            for source in self.scan(language).extraction.files.values()
            for function in source.functions
            if function.name == "example_types"
        )

    def java_field(self, name: str) -> SourceTypeNode:
        source = self.source("java", "example/consumer/ExampleConsumer.java")
        return next(field.type.root for field in source.declarations[0].properties if field.name == name)

    def php_parameter(self, index: int) -> SourceTypeObservation:
        return self.function("php").parameters[index].type
