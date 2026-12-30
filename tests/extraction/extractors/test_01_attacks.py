import pytest

from modwire.application import SourceParseError

from ...support.native_source import NativeSource
from ..base_test import ExtractionTestCase


class TestNativeAttacks(ExtractionTestCase):
    def test_rejects_invalid_nested_source(self, native_source: NativeSource) -> None:
        if native_source.language != "python":
            name = native_source.path("src/example_invalid")
            root = self.project({name: native_source.invalid.read_text()})
            with pytest.raises(SourceParseError) as raised:
                self.application.generate_queryable_map(native_source.language, root, self.scan_policy())
            assert raised.value.language == native_source.language
            assert raised.value.path == str(root / name)
            assert raised.value.line >= 1 and raised.value.diagnostic
            return
        with pytest.raises(SourceParseError) as raised:
            self.extract(
                self.fixture_files("behavioral/extraction/extractors/01_attacks/rejects_invalid_python_source")
            )
        assert raised.value.language == "python"
        assert raised.value.path.endswith("src/example_invalid.py")
        assert raised.value.line == 1
        assert raised.value.column == 1

    def test_preserves_nested_source_identity(self, native_source: NativeSource) -> None:
        name = native_source.path("example_virtual/example")
        root = self.project({name: native_source.valid.read_text()})
        result = self.application.generate_queryable_map(native_source.language, root, self.scan_policy())
        assert result.source_ids() == (name,)
        assert result.classes().first().item.name == "ExampleValue"
