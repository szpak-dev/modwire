import os
import shutil

import pytest

from modwire.application import ExtractorContractViolation, SourceParseError

from ...support.extractor_contract_failure import ExtractorContractFailure
from ..base_test import CliTestCase


class TestRuntimeFailuresAndRecovery(CliTestCase):
    @pytest.mark.parametrize("language", ("ruby", "typescript"))
    @pytest.mark.parametrize("output", ("{", "[]", "null", "example invalid output"))
    def test_invalid_runtime_output_is_rejected_and_real_runtime_recovers(self, language: str, output: str) -> None:
        sources = self.repository / "tests/fixtures/extraction_lifecycle" / language / "valid"
        runtime = self.workspace / "runtime"
        runtime.mkdir()
        executable = runtime / ("ruby" if language == "ruby" else "node")
        shutil.copyfile(self.repository / "tests/fixtures/runtime_environment/invalid-output", executable)
        executable.chmod(0o755)
        result = self.failure_consumer(
            sources,
            language,
            {**os.environ, "PATH": str(runtime) + os.pathsep + os.environ["PATH"], "EXAMPLE_RUNTIME_OUTPUT": output},
        )

        assert result.returncode == 0, result.stderr
        failure = ExtractorContractFailure.model_validate_json(result.stdout)
        assert failure.language == language
        assert failure.violation is ExtractorContractViolation.INVALID_OUTPUT
        recovered = self.application.generate_map(language, str(sources), self.scan_policy())
        assert len(recovered.extraction.files) == 1
        assert next(iter(recovered.extraction.files.values())).declarations[0].name == "ExampleValue"

    @pytest.mark.parametrize("invalid_position", (0, 1, 2))
    def test_java_reports_an_invalid_source_and_recovers_without_partial_results(self, invalid_position: int) -> None:
        valid = self.repository / "tests/fixtures/call_occurrences/java/ExampleCalls.java"
        invalid = self.repository / "tests/fixtures/code_map_reuse/native_failure/java/Broken.java"
        for index in range(3):
            shutil.copyfile(invalid if index == invalid_position else valid, self.workspace / f"Example{index}.java")

        with pytest.raises(SourceParseError) as raised:
            self.application.generate_map("java", str(self.workspace), self.scan_policy())

        assert raised.value.path.endswith(f"Example{invalid_position}.java")
        shutil.copyfile(valid, self.workspace / f"Example{invalid_position}.java")
        recovered = self.application.generate_map("java", str(self.workspace), self.scan_policy())
        assert tuple(recovered.extraction.files) == tuple(f"Example{index}.java" for index in range(3))
        assert all(source.calls for source in recovered.extraction.files.values())

    def test_java_mixed_sources_keep_their_own_facts_across_repeated_scans(self) -> None:
        fixture = self.repository / "tests/fixtures/call_occurrences/java"
        for index, name in enumerate(("ExampleMixedCalls.java", "ExampleCalls.java") * 3):
            shutil.copyfile(fixture / name, self.workspace / f"Example{index}.java")

        first = self.application.generate_map("java", str(self.workspace), self.scan_policy())
        repeated = self.application.generate_map("java", str(self.workspace), self.scan_policy())

        assert tuple(first.extraction.files) == tuple(f"Example{index}.java" for index in range(6))
        assert all(source.calls for source in first.extraction.files.values())
        assert first.extraction.files["Example0.java"].declarations[0].name == "ExampleMixedCalls"
        assert first.extraction.files["Example1.java"].declarations[0].name == "ExampleCalls"
        assert repeated == first

    def test_python_invalid_source_rejects_the_scan_and_recovers(self) -> None:
        shutil.copytree(
            self.repository / "tests/fixtures/command_transport/python/valid", self.workspace, dirs_exist_ok=True
        )
        invalid = self.workspace / "example_invalid.py"
        shutil.copyfile(self.repository / "tests/fixtures/command_transport/python/invalid/example_invalid.py", invalid)

        with pytest.raises(SourceParseError) as raised:
            self.application.generate_map("python", str(self.workspace), self.scan_policy())

        assert raised.value.path.endswith("example_invalid.py")
        invalid.unlink()
        recovered = self.application.generate_map("python", str(self.workspace), self.scan_policy())
        assert tuple(recovered.extraction.files) == ("example.py", "example_second.py")
        assert recovered.extraction.files["example.py"].declarations[0].name == "ExampleValue"
        assert recovered.extraction.files["example_second.py"].declarations[0].name == "ExampleOther"

    @pytest.mark.parametrize("language", ("python", "typescript", "php", "java", "ruby"))
    def test_empty_project_returns_an_empty_map(self, language: str) -> None:
        result = self.application.generate_map(language, str(self.workspace), self.scan_policy())

        assert not result.extraction.files
        assert not result.extraction.manifest.sources
        assert not result.dependency_graph.nodes
        assert not result.dependency_graph.edges
