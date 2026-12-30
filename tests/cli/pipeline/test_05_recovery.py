import shutil

import pytest

from modwire.application import SourceParseError

from ...support.native_source import NativeSource
from .base_test import NativeExtractionTestCase


class TestExtractionRecovery(NativeExtractionTestCase):
    @pytest.mark.parametrize("language", ("python", "typescript", "php", "java", "ruby"))
    def test_failed_extraction_does_not_poison_the_application(self, language: str) -> None:
        fixtures = self.repository / "tests/fixtures/extraction_lifecycle" / language
        source = next((fixtures / "invalid").iterdir())
        shutil.copyfile(source, self.workspace / source.name)
        with pytest.raises(SourceParseError):
            self.extract_project(language)
        shutil.copytree(fixtures / "valid", self.workspace, dirs_exist_ok=True)
        result = self.extract_project(language)
        assert tuple(result.extraction.files) == (source.name,)
        assert result.extraction.files[source.name].declarations[0].name == "ExampleValue"

    def test_removed_sources_disappear_on_the_next_request(self, native_source: NativeSource) -> None:
        first = native_source.path("example_first")
        second = native_source.path("example_second")
        self.write_files({first: native_source.valid.read_text(), second: native_source.before.read_text()})
        assert tuple(self.extract_project(native_source.language).extraction.files) == (first, second)
        (self.workspace / first).unlink()
        assert tuple(self.extract_project(native_source.language).extraction.files) == (second,)

    def test_source_changes_are_visible_to_the_same_application(self, native_source: NativeSource) -> None:
        name = native_source.valid.name
        for expected in ("ExampleFirst", "ExampleSecond"):
            self.write_files({name: native_source.valid.read_text().replace("ExampleValue", expected)})
            result = self.extract_project(native_source.language)
            assert result.extraction.files[name].declarations[0].name == expected
