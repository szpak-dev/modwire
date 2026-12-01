import pytest

from modwire.application import SourceParseError

from ..base_test import ExtractionTestCase


class TestPythonAttacks(ExtractionTestCase):
    def test_rejects_invalid_python_source(self) -> None:
        with pytest.raises(SourceParseError) as raised:
            self.extract(
                self.fixture_files("behavioral/extraction/extractors/01_attacks/rejects_invalid_python_source")
            )
        assert raised.value.language == "python"
        assert raised.value.path.endswith("src/example_invalid.py")
        assert raised.value.line == 1
        assert raised.value.column == 1

    def test_preserves_nested_source_identity(self) -> None:
        result = self.extract(
            self.fixture_files("behavioral/extraction/extractors/01_attacks/preserves_nested_source_identity")
        )
        assert result.source_ids() == ("example_virtual/example.py",)
        assert result.classes().first().item.name == "ExampleValue"
