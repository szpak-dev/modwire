import pytest

from modwire.application import SourceParseError

from ...support.native_source import NativeSource
from .base_test import NativeExtractionTestCase


class TestBatchFailure(NativeExtractionTestCase):
    def test_a_late_invalid_file_prevents_returning_a_partial_map_and_allows_recovery(
        self, native_source: NativeSource
    ) -> None:
        valid = native_source.valid.read_text()
        sources = {native_source.path(f"example_{index:04d}"): valid for index in range(1001)}
        last = native_source.path("example_1000")
        sources[last] = native_source.invalid.read_text()
        self.write_files(sources)
        with pytest.raises(SourceParseError) as error:
            self.extract_project(native_source.language)
        assert error.value.language == native_source.language
        assert error.value.path.endswith(last)
        self.write_files({last: valid.replace("ExampleValue", "ExampleRecovered")})
        result = self.extract_project(native_source.language)
        assert tuple(result.extraction.files) == tuple(sources)
        assert result.extraction.files[last].declarations[0].name == "ExampleRecovered"
