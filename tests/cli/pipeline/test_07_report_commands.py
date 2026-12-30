import pytest

from modwire.application import CacheOptions, CacheStage, CodeMap, ModwireApplication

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

    def full_report(self, path: str) -> str:
        return (
            "Architecture Map\n├── Modules\n│   └── example-package\n"
            f"│       └── {path}\n└── Layers\nArchitecture checks passed.\n"
        )

    def test_explicit_and_legacy_commands_preserve_exit_status_and_output(self, native_source: NativeSource) -> None:
        self.write_native_project(native_source, 1)
        explicit = self.run_cli(("report", "--language", native_source.language))
        legacy = self.run_cli(("--language", native_source.language))
        assert explicit.returncode == legacy.returncode == 0
        assert explicit.stdout == legacy.stdout == self.full_report(native_source.path("src/example"))
        assert explicit.stderr == legacy.stderr == ""

    def test_summary_omits_file_listing(self, native_source: NativeSource) -> None:
        self.write_native_project(native_source, 1)
        result = self.run_cli(("report", "--language", native_source.language, "--summary"))
        assert result.returncode == 0, result.stderr
        assert result.stderr == ""
        assert result.stdout == "Architecture Map\n└── example-package\nArchitecture checks passed.\n"

    def test_violation_sets_a_nonzero_exit_status(self, native_source: NativeSource) -> None:
        self.write_native_project(native_source, 0)
        result = self.run_cli(("report", "--language", native_source.language, "--summary"))
        assert result.returncode == 1
        assert result.stderr == ""
        limit = "max_classes_per_file" if native_source.language == "java" else "max_functions_per_file"
        assert limit in result.stdout
        assert native_source.path("src/example") in result.stdout

    def test_architecture_root_selects_only_the_requested_project(
        self, native_source: NativeSource, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.write_native_project(native_source, 0)
        name = native_source.path("src/example_empty")
        passing = self.project({name: self.fixture_source(native_source.path("batch_scheduling/empty"))})
        failing = self.project({native_source.path("src/example_bad"): native_source.before.read_text()})
        monkeypatch.chdir(self.workspace)
        command = ("report", "--language", native_source.language, "--architecture-root")
        for root in (passing, failing, passing):
            status = self.application.run((*command, str(root)))
            report = capsys.readouterr()
            assert report.err == ""
            if root == passing:
                assert status == 0
                assert report.out == self.full_report(name)
            else:
                assert status == 1
                assert native_source.path("src/example_bad") in report.out
                assert name not in report.out and native_source.path("src/example") not in report.out

    def test_cache_clear_isolates_the_selected_directory_and_namespace(
        self, native_source: NativeSource, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.write_native_project(native_source, 1)
        directory = self.workspace / "example-cache"
        selected = ("--cache-directory", str(directory), "--cache-namespace", "example-selected")
        retained = ("--cache-directory", str(directory), "--cache-namespace", "example-retained")
        other = ("--cache-directory", str(self.workspace / "example-another"), "--cache-namespace", "example-selected")
        report = ("report", "--language", native_source.language, "--architecture-root", str(self.workspace))
        monkeypatch.chdir(self.workspace)
        for options in (selected, retained, other):
            status = self.application.run((*report, *options))
            output = capsys.readouterr()
            assert (status, output.out, output.err) == (0, self.full_report(native_source.path("src/example")), "")
        assert not (self.workspace / ".modwire/cache").exists()
        expected = self.application.generate_map(native_source.language, self.workspace, self.scan_policy())
        for flags, hits in ((selected, 1), (retained, 1), (other, 1), (selected, 0), (selected, 1)):
            if hits == 0:
                cleared = self.run_cli(("cache-clear", *selected))
                assert (cleared.returncode, cleared.stdout, cleared.stderr) == (0, "", "")
                for kept in (retained, other):
                    self.assert_cache_outcome(native_source, kept, 1, expected)
            self.assert_cache_outcome(native_source, flags, hits, expected)

    def assert_cache_outcome(self, source: NativeSource, flags: tuple[str, ...], hits: int, expected: CodeMap) -> None:
        options = CacheOptions(directory=flags[1], namespace=flags[3], max_bytes=536870912)
        reopened = ModwireApplication.create().generate_map_cached_with_diagnostics(
            source.language, self.workspace, self.scan_policy(), options
        )
        assert reopened.value == expected
        outcome = reopened.outcome(CacheStage.CODE_MAP)
        assert (outcome.namespace, outcome.hits, outcome.misses) == (options.namespace, hits, 1 - hits)
