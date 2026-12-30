from ...support.native_source import NativeSource
from ..base_test import CliTestCase


class TestReportCommands(CliTestCase):
    def write_native_project(self, source: NativeSource, limit: int) -> None:
        template = self.fixture_source("behavioral/cli/base_test/architecture.yaml.template")
        if source.language == "java":
            template = template.replace("max_functions_per_file", "max_classes_per_file")
        self.write_files(
            {
                source.path("src/example"): source.before.read_text(),
                ".modwire/architecture.yaml": template.replace("@FUNCTION_LIMIT@", str(limit)),
            }
        )

    def test_explicit_and_legacy_commands_preserve_exit_status_and_output(self, native_source: NativeSource) -> None:
        self.write_native_project(native_source, 1)
        explicit = self.run_cli(("report", "--language", native_source.language))
        legacy = self.run_cli(("--language", native_source.language))
        assert explicit.returncode == legacy.returncode == 0
        assert explicit.stdout == legacy.stdout
        assert "Architecture checks passed." in explicit.stdout

    def test_summary_omits_file_listing(self, native_source: NativeSource) -> None:
        self.write_native_project(native_source, 1)
        result = self.run_cli(("report", "--language", native_source.language, "--summary"))
        assert result.returncode == 0, result.stderr
        assert "Architecture checks passed." in result.stdout
        assert native_source.path("src/example") not in result.stdout

    def test_violation_sets_a_nonzero_exit_status(self, native_source: NativeSource) -> None:
        self.write_native_project(native_source, 0)
        result = self.run_cli(("report", "--language", native_source.language, "--summary"))
        assert result.returncode == 1
        limit = "max_classes_per_file" if native_source.language == "java" else "max_functions_per_file"
        assert limit in result.stdout
        assert native_source.path("src/example") in result.stdout
