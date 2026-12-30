import json
import os
import shutil
from pathlib import Path

import pytest

from modwire.application import (
    DuplicateIdentityError,
    SourceParseError,
    UnsupportedLanguageError,
)

from ...support.code_map_fixture.fixture_contract import PolyglotFixtureContract
from ...support.code_map_fixture.language_capability_matrix.values.names.language_id import LanguageId
from ...support.extractor_execution_failure import ExtractorExecutionFailure
from ...support.native_source import NativeSource
from .base_test import NativeExtractionTestCase


class TestNativeExtractionAttacks(NativeExtractionTestCase):
    @pytest.mark.parametrize("language", ("python", "typescript", "php", "java", "ruby"))
    def test_reports_native_parser_failure(self, language: str) -> None:
        fixture = self.repository / "tests/fixtures/extraction_lifecycle" / language / "invalid"
        source = next(fixture.iterdir())
        shutil.copyfile(source, self.workspace / source.name)
        with pytest.raises(SourceParseError) as raised:
            self.extract_project(language)
        assert raised.value.language == language
        assert raised.value.path.endswith(source.name)
        assert raised.value.line > 0
        assert raised.value.column > 0

    def test_extraction_recovers_after_a_source_parse_failure(self, native_source: NativeSource) -> None:
        target = self.workspace / native_source.valid.name
        shutil.copyfile(native_source.invalid, target)
        with pytest.raises(SourceParseError):
            self.extract_project(native_source.language)
        shutil.copyfile(native_source.valid, target)
        recovered = self.extract_project(native_source.language)
        assert tuple(recovered.extraction.files) == (target.name,)

    def test_runtime_lookup_from_the_cli_environment(self, native_source: NativeSource) -> None:
        template = self.fixture_source("behavioral/cli/base_test/architecture.yaml.template")
        self.write_files(
            {
                native_source.path("src/example"): native_source.valid.read_text(),
                ".modwire/architecture.yaml": template.replace("@FUNCTION_LIMIT@", "1"),
            }
        )
        result = self.run_cli_with_environment(
            ("report", "--language", native_source.language), {**os.environ, "PATH": ""}
        )
        if native_source.language == "python":
            assert result.returncode == 0
            assert "Architecture checks passed." in result.stdout
        else:
            assert result.returncode != 0
            assert (
                f"{native_source.language} extractor runtime is not available on PATH: {native_source.executable}"
                in result.stderr
            )

    def test_missing_ruby_startup_file_fails_and_recovers_with_real_runtime(self, native_source: NativeSource) -> None:
        root = native_source.valid.parent
        missing = self.workspace / "example_missing_library.rb"
        result = self.failure_consumer(root, native_source.language, {**os.environ, "RUBYOPT": f"-r{missing}"})
        assert result.returncode == 0, result.stderr
        if native_source.language != "ruby":
            assert json.loads(result.stdout) == {"type": "success"}
            return
        failure = ExtractorExecutionFailure.model_validate_json(result.stdout)
        assert failure.language == "ruby"
        assert "cannot load such file" in failure.diagnostic
        assert str(missing) in failure.diagnostic
        recovered = self.application.generate_map("ruby", str(root), self.scan_policy())
        assert recovered.extraction.files["example.rb"].declarations[0].name == "ExampleValue"

    def test_incompatible_prism_fails_and_recovers_with_real_runtime(self, native_source: NativeSource) -> None:
        root = native_source.valid.parent
        result = self.failure_consumer(
            root,
            native_source.language,
            {
                **os.environ,
                "GEM_HOME": str(self.workspace / "gems"),
                "GEM_PATH": str(self.workspace / "gems"),
                "RUBYLIB": "",
                "RUBYOPT": "--disable-gems",
            },
        )
        assert result.returncode == 0, result.stderr
        if native_source.language != "ruby":
            assert json.loads(result.stdout) == {"type": "success"}
            return
        failure = ExtractorExecutionFailure.model_validate_json(result.stdout)
        assert failure.language == "ruby"
        assert "Prism 1.9.x is required." in failure.diagnostic
        recovered = self.application.generate_map("ruby", str(root), self.scan_policy())
        assert recovered.extraction.files["example.rb"].declarations[0].name == "ExampleValue"

    def test_incompatible_ruby_fails_before_loading_prism_and_recovers(self, native_source: NativeSource) -> None:
        root = native_source.valid.parent
        contract = PolyglotFixtureContract(self.repository)
        requirement = contract.matrix.languages[LanguageId("ruby")].contract.runtime
        assert "MODWIRE_TEST_REJECTED_RUBY" in os.environ, "Configure the rejected Ruby described in contributing."
        executable = Path(os.environ["MODWIRE_TEST_REJECTED_RUBY"])
        assert executable.is_absolute() and executable.is_file()
        rejected_bin = self.workspace / "rejected-runtime"
        rejected_bin.mkdir()
        (rejected_bin / requirement.runtime.value).symlink_to(executable)
        result = self.failure_consumer(
            root,
            native_source.language,
            {**os.environ, "PATH": str(rejected_bin) + os.pathsep + os.environ["PATH"], "RUBYOPT": ""},
        )
        assert result.returncode == 0, result.stderr
        if native_source.language != "ruby":
            assert json.loads(result.stdout) == {"type": "success"}
            return
        failure = ExtractorExecutionFailure.model_validate_json(result.stdout)
        assert failure.language == "ruby"
        assert "Ruby 4.0.x is required." in failure.diagnostic
        recovered = self.application.generate_map("ruby", str(root), self.scan_policy())
        assert recovered.extraction.files["example.rb"].declarations[0].name == "ExampleValue"

    def test_rejects_an_unsupported_language(self) -> None:
        with pytest.raises(UnsupportedLanguageError) as raised:
            self.extract_project("example_unknown")
        assert raised.value.language == "example_unknown"
        assert raised.value.supported_languages == self.application.supported_languages()

    def test_reports_duplicate_module_identities(self, native_source: NativeSource) -> None:
        self.write_files(self.fixture_files("behavioral/cli/pipeline/01_attacks/reports_duplicate_module_identities"))
        if native_source.language != "typescript":
            name = native_source.path("example_component")
            shutil.copyfile(native_source.valid, self.workspace / name)
            assert tuple(self.extract_project(native_source.language).extraction.files) == (name,)
            return
        with pytest.raises(DuplicateIdentityError) as raised:
            self.extract_project("typescript")
        assert raised.value.identity == "example_component"
        assert raised.value.existing_file_id == "example_component.ts"
        assert raised.value.duplicate_file_id == "example_component.tsx"
