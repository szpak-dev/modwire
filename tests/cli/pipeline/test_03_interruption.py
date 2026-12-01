import pytest

from modwire.application import SourceParseError

from .base_test import NativeExtractionTestCase


class TestBatchFailure(NativeExtractionTestCase):
    def test_a_late_invalid_file_prevents_returning_a_partial_map_and_allows_recovery(self) -> None:
        sources = {
            f"example_{index:04d}.py": self.fixture_source("behavioral/cli/pipeline/03_interruption/example_2.py")
            for index in range(1001)
        }
        sources["example_1000.py"] = self.fixture_source("behavioral/cli/pipeline/03_interruption/example_1.py")
        self.write_files(sources)
        with pytest.raises(SourceParseError):
            self.extract_project("python")
        self.write_files(
            self.fixture_files(
                "behavioral/cli/pipeline/03_interruption/a_late_invalid_file_prevents_returning_a_partial_map_and_allows_recovery"
            )
        )
        result = self.extract_project("python")
        assert tuple(result.extraction.files) == tuple(sources)
        assert result.extraction.files["example_1000.py"].declarations[0].name == "ExampleRecovered"
