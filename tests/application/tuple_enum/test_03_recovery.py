import pytest

from modwire.application import (
    CacheStage,
    CodeMap,
    ModwireApplication,
    SourcePropertyPayloadKind,
)

from ...support.native_source import NativeSource
from .base import TupleEnumCase


class TestRecovery(TupleEnumCase):
    def test_python_enum_classification_follows_source_edits_and_recovers(self, native_source: NativeSource) -> None:
        language = native_source.language
        if language != "python":
            fixture = next((self.repository / "tests/fixtures/tuple_enum" / language).glob(f"*{native_source.suffix}"))
            path = self.workspace / fixture.name
            path.write_bytes(fixture.read_bytes())
            original = self.application.generate_map(language, self.workspace, self.scan_policy())
            self.assert_native_members(original)
            path.write_bytes(native_source.valid.read_bytes())
            changed = self.application.generate_map(language, self.workspace, self.scan_policy())
            (source,) = changed.extraction.files.values()
            assert [item.name for item in source.declarations] == ["ExampleValue"]
            assert not source.declarations[0].properties
            path.write_bytes(fixture.read_bytes())
            assert self.application.generate_map(language, self.workspace, self.scan_policy()) == original
            return
        path = self.workspace / "example.py"
        original_source = self.fixture_source("tuple_enum/python/example.py")
        path.write_text(original_source, encoding="utf-8")
        first = self.application.generate_map("python", self.workspace, self.scan_policy())
        original = self.example_properties(first, "ExampleValues")
        assert any(item.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER for item in original)
        path.write_text(self.fixture_source("tuple_enum/python/example_shadow.py"), encoding="utf-8")
        changed = self.application.generate_map("python", self.workspace, self.scan_policy())
        properties = self.example_properties(changed, "ExampleValues")
        assert {item.name for item in properties} == {"EXAMPLE_INT", "EXAMPLE_STRING"}
        assert all(item.payload.kind is SourcePropertyPayloadKind.ORDINARY for item in properties)
        path.write_text(original_source, encoding="utf-8")
        assert self.application.generate_map("python", self.workspace, self.scan_policy()) == first

    @pytest.mark.parametrize("language", ("python", "typescript", "php", "java", "ruby"))
    def test_map_round_trip_and_repeated_scan_preserve_all_tuple_and_enum_evidence(self, language: str) -> None:
        original = self.example_map(language)
        assert CodeMap.model_validate_json(original.to_json()) == original
        assert self.example_map(language) == original

    @pytest.mark.parametrize("language", ("python", "typescript", "php", "java", "ruby"))
    def test_cold_and_reopened_warm_cache_preserve_tuple_and_enum_evidence(self, language: str) -> None:
        root = self.repository / "tests/fixtures/code_map/tuple_enum" / language
        uncached = self.application.generate_map(language, root, self.scan_policy())
        options = self.cache_options("example-tuple-enum")
        cold = self.application.generate_map_cached_with_diagnostics(language, root, self.scan_policy(), options)
        warm = ModwireApplication.create().generate_map_cached_with_diagnostics(
            language, root, self.scan_policy(), options
        )
        assert cold.value == uncached == warm.value
        assert cold.outcome(CacheStage.CODE_MAP).misses == 1
        assert cold.outcome(CacheStage.CODE_MAP).stored == 1
        assert warm.outcome(CacheStage.CODE_MAP).hits == 1
        assert warm.outcome(CacheStage.CODE_MAP).computed == 0
        assert CodeMap.model_validate_json(warm.value.to_json()) == uncached
