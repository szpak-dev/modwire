from pathlib import Path

from modwire.application import (
    CapabilityStatus,
    CodeMap,
    FileId,
    ModwireApplication,
    ScanPolicy,
    SourceBindingKind,
    SourceFile,
    SourceFunction,
    SourceResolvedTarget,
    SourceTypeKind,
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

    def consumer(self, language: str) -> SourceFile:
        return self.source(
            language,
            {
                "python": "example_consumer.py",
                "typescript": "example_consumer.ts",
                "java": "example/consumer/ExampleConsumer.java",
                "php": "ExampleConsumer.php",
                "ruby": "example_consumer.rb",
            }[language],
        )

    def reference(self, language: str) -> SourceTypeNode:
        if language == "java":
            return self.java_field("exampleShort")
        if language == "ruby":
            return self.consumer(language).declaration_relations[0].target_type.root
        if language == "php":
            return self.php_parameter(2).root.children[1]
        return self.function(language).parameters[0].type.root.children[0]

    def assert_provider(self, language: str) -> None:
        paths = {
            "java": "example/provider/ExampleBox.java",
            "php": "ExampleProvider.php",
            "typescript": "example_provider.ts",
            "python": "example_provider.py",
            "ruby": "example_consumer.rb",
        }
        provider = self.source(language, paths[language]).declarations[0]
        form = self.reference(language).form
        assert form.kind is SourceTypeKind.NAMED
        assert form.name == {"java": "ExampleBox", "ruby": "ExampleBase"}.get(language, "ExampleAlias")
        assert form.target == SourceResolvedTarget(declaration_id=provider.declaration_id)

    def assert_parameter_signatures(self, language: str) -> None:
        result = self.scan(language)
        source = self.consumer(language)
        if language in ("python", "typescript"):
            parameters = self.function(language).parameters
            ordered, empty = (p.type for p in parameters[:2])
            assert ordered.root.form.kind is empty.root.form.kind is SourceTypeKind.CALLABLE
            assert len(ordered.root.children) == 3 and len(empty.root.children) == 1
            assert ordered.limitations == empty.limitations == ()
            return
        assert result.producer.extractor.type_forms[SourceTypeKind.CALLABLE] is CapabilityStatus.UNSUPPORTED
        slots = [p.type for item in source.canonical_callables() for p in item.parameters]
        assert slots
        assert all(SourceTypeKind.CALLABLE not in result.type_kinds(slot) for slot in slots)
        if language == "ruby":
            assert all(slot.root.form.kind is SourceTypeKind.ABSENT and not slot.limitations for slot in slots)
        if language == "php":
            assert [gap.node_path for slot in slots for gap in slot.limitations] == [(), (0,), (0,)]

    def assert_return_context(self, language: str) -> None:
        result = self.scan(language)
        source = self.consumer(language)
        callables = source.canonical_callables()
        name = "example_void" if language == "ruby" else "example_explicit"
        explicit = next(item for item in callables if item.name == name)
        if language == "ruby":
            assert result.producer.extractor.type_forms[SourceTypeKind.NO_RESULT] is CapabilityStatus.UNSUPPORTED
            assert all(item.return_type.root.form.kind is SourceTypeKind.ABSENT for item in callables)
        else:
            assert result.type_tokens(explicit.return_type) == ("no_result",)
            named = next(item for item in callables if item.name == "example_named")
            form = named.return_type.root.form
            assert form.kind is SourceTypeKind.NAMED and form.target.kind is SourceBindingKind.UNRESOLVED
        assert all(
            parameter.type.root.form.kind is not SourceTypeKind.NO_RESULT
            for item in callables
            for parameter in item.parameters
        )
        assert all(
            field.type.root.form.kind is not SourceTypeKind.NO_RESULT
            for owner in source.declarations
            for field in owner.properties
        )
