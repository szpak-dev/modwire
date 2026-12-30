import shutil

import pytest

from modwire.application import SourceCallResolution, SourceParseError, SourceScopeKind

from ...support.code_map_fixture.fixture_contract import PolyglotFixtureContract
from ...support.native_source import NativeSource
from .base_test import NativeExtractionTestCase


class TestNativeExtractionInvariants(NativeExtractionTestCase):
    def test_native_languages_preserve_dependency_resolution(self) -> None:
        for key, projection in PolyglotFixtureContract(self.repository).projection_cases():
            language = key.value
            result = self.fixture_map(language)
            assert projection.matches_dependencies(result.code_map), language
            assert result.tracked_dependency_edges().count() == 7, language
            assert result.external_dependency_edges().count() == 1, language
            assert result.code_map.extraction.files_excluded == 0, language
            assert result.code_map.extraction.directories_pruned == 1, language
            assert result.code_map.extraction.files_found == len(result.source_ids()), language

    def test_discovers_each_fixture_language(self) -> None:
        for language in self.application.supported_languages():
            assert self.application.discover(self.fixture_root(language), self.scan_policy()) == (language,)

    def test_configured_exclusions_remove_files_from_the_map(self, native_source: NativeSource) -> None:
        selected = native_source.path("src/example")
        skip = native_source.path("src/example_skip")
        generated = native_source.path("src/example_generated/example")
        self.write_files(
            {
                selected: native_source.valid.read_text(),
                skip: native_source.invalid.read_text(),
                generated: native_source.invalid.read_text(),
            }
        )
        result = self.application.generate_map(
            native_source.language,
            self.workspace,
            self.configured_scan_policy(("src/example_generated/**", skip), False),
        )
        assert tuple(result.extraction.files) == (selected,)
        assert result.extraction.files_excluded == 1
        assert result.extraction.directories_pruned == 1

    def test_hidden_directories_are_scanned_without_a_caller_exclusion(self, native_source: NativeSource) -> None:
        name = native_source.path(".example_hidden/example")
        self.write_files({name: native_source.valid.read_text()})
        result = self.extract_project(native_source.language)
        assert tuple(result.extraction.files) == (name,)
        assert result.extraction.directories_pruned == 0

    @pytest.mark.parametrize("follow", (False, True))
    def test_symlink_directory_traversal_obeys_policy(self, native_source: NativeSource, follow: bool) -> None:
        external = self.project({native_source.valid.name: native_source.valid.read_text()})
        root = self.project({})
        (root / "example_link").symlink_to(external, target_is_directory=True)
        policy = self.configured_scan_policy((), True) if follow else self.scan_policy()
        result = self.application.generate_map(native_source.language, root, policy)
        expected = (f"example_link/{native_source.valid.name}",) if follow else ()
        assert tuple(result.extraction.files) == expected

    @pytest.mark.parametrize("fixture", ("nonliteral_import", "nonliteral_export"))
    def test_typescript_rejects_nonliteral_module_specifiers(self, native_language: str, fixture: str) -> None:
        if native_language != "typescript":
            self.write_files(self.fixture_files(f"implementation_manifest/{native_language}/dependencies"))
            shutil.copyfile(
                self.repository / "tests/fixtures/command_transport" / fixture / "example.ts",
                self.workspace / "example.ts",
            )
            result = self.extract_project(native_language)
            (source,) = result.extraction.files.values()
            assert source.imports
            assert all(item.resolution == "external" and item.target_file_id is None for item in source.imports)
            return
        shutil.copyfile(
            self.repository / "tests/fixtures/command_transport" / fixture / "example.ts",
            self.workspace / "example.ts",
        )
        with pytest.raises(SourceParseError) as raised:
            self.extract_project("typescript")

        assert raised.value.language == "typescript"
        assert raised.value.line == 1
        assert raised.value.column > 1
        assert "string literal" in raised.value.diagnostic

    def test_php_preserves_anonymous_class_construction(self, native_language: str) -> None:
        if native_language != "php":
            self.write_files(self.fixture_files(f"call_occurrences/{native_language}"))
            result = self.extract_project(native_language)
            declarations = [item for source in result.extraction.files.values() for item in source.declarations]
            (value,) = [item for item in declarations if item.name.split(".")[-1] == "ExampleValue"]
            if native_language in ("java", "ruby"):
                assert value.placement.lexical_scope.kind is SourceScopeKind.DECLARATION
                assert value.placement.lexical_scope.declaration_id.qualified_name == "ExampleMixedCalls"
            else:
                assert value.placement.lexical_scope.kind is SourceScopeKind.FILE
            return
        shutil.copyfile(
            self.repository / "tests/fixtures/command_transport/anonymous_class/example.php",
            self.workspace / "example.php",
        )
        result = self.extract_project("php")
        source = result.extraction.files["example.php"]
        factory, anonymous = source.declarations
        method = factory.methods[0]
        assert factory.name == "ExampleFactory"
        assert anonymous.placement.lexical_scope.kind is SourceScopeKind.DECLARATION
        assert anonymous.placement.lexical_scope.declaration_id == method.declaration_id
        assert len(source.calls) == 1
        assert source.calls[0].source_callable_id == method.declaration_id
        assert source.calls[0].resolution is SourceCallResolution.DYNAMIC

    def test_large_source_input_keeps_every_file_and_identity(self, native_source: NativeSource) -> None:
        names = tuple(native_source.path(f"example_{index:04d}") for index in range(1001))
        self.write_files({name: native_source.valid.read_text() for name in names})
        result = self.extract_project(native_source.language)
        assert len(result.extraction.files) == 1001
        assert tuple(result.extraction.files) == names
