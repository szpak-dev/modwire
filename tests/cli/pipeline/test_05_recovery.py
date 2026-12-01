import shutil

import pytest

from modwire.application import SourceParseError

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

    def test_removed_sources_disappear_on_the_next_request(self) -> None:
        self.write_files(
            self.fixture_files("behavioral/cli/pipeline/05_recovery/removed_sources_disappear_on_the_next_request")
        )
        assert len(self.extract_project("python").extraction.files) == 2
        (self.workspace / "example_first.py").unlink()
        assert tuple(self.extract_project("python").extraction.files) == ("example_second.py",)

    def test_source_changes_are_visible_to_the_same_application(self) -> None:
        self.write_files(
            self.fixture_files("behavioral/cli/pipeline/05_recovery/source_changes_are_visible_to_the_same_application")
        )
        assert self.extract_project("python").extraction.files["example.py"].declarations[0].name == "ExampleFirst"
        self.write_files(
            self.fixture_files(
                "behavioral/cli/pipeline/05_recovery/source_changes_are_visible_to_the_same_application_2"
            )
        )
        assert self.extract_project("python").extraction.files["example.py"].declarations[0].name == "ExampleSecond"
