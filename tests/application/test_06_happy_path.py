import json
import subprocess
import sys
from pathlib import Path

import pytest

from modwire.application import ModwireApplication

from .base_test import ApplicationTestCase


class TestModwireApplication(ApplicationTestCase):
    @pytest.fixture(scope="module")
    def wheel(self, tmp_path_factory: pytest.TempPathFactory) -> Path:
        distribution = tmp_path_factory.mktemp("example-distribution")
        subprocess.run(
            ("uv", "build", "--wheel", "--out-dir", str(distribution)),
            cwd=self.repository,
            check=True,
        )
        (wheel,) = distribution.glob("modwire-*.whl")
        return wheel

    def installed_consumer(
        self, wheel: Path, script: str, root: Path, language: str
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            (
                "uv",
                "run",
                "--isolated",
                "--no-project",
                "--python",
                sys.executable,
                "--with",
                str(wheel),
                "python",
                "-I",
                str(self.repository / "scripts" / script),
                str(root),
                "--language",
                language,
            ),
            cwd=self.workspace,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_separate_applications_produce_the_same_public_result(self) -> None:
        root = self.repository / "tests/fixtures/extraction_lifecycle/python/valid"
        application = ModwireApplication.create()

        original = self.application.generate_map("python", str(root), self.scan_policy())
        independent = application.generate_map("python", str(root), self.scan_policy())

        assert independent == original
        assert independent.extraction.files["example.py"].declarations[0].name == "ExampleValue"

    def test_public_application_exposes_the_report_catalog(self) -> None:
        assert tuple(item.id for item in self.application.catalog().reports) == (
            "architecture.map",
            "architecture.violations.flow",
            "architecture.violations.shape",
            "architecture.insights",
        )

    @pytest.mark.parametrize("language", ("python", "ruby"))
    def test_installed_distribution_configures_maps_and_reports_source(self, wheel: Path, language: str) -> None:
        project = self.repository / "tests/fixtures/extraction_lifecycle" / language / "valid"
        result = self.installed_consumer(wheel, "verify_consumer.py", project, language)
        assert result.returncode == 0, result.stderr

    @pytest.mark.parametrize("language", ("typescript", "ruby"))
    def test_installed_distribution_reports_non_python_parse_failure(self, wheel: Path, language: str) -> None:
        project = self.repository / "tests/fixtures/extraction_lifecycle" / language / "invalid"
        result = self.installed_consumer(wheel, "verify_failure_consumer.py", project, language)

        assert result.returncode == 0, result.stderr
        failure = json.loads(result.stdout)
        assert failure["type"] == "SourceParseError"
        assert failure["language"] == language
        assert failure["path"].endswith(next(project.iterdir()).name)
        assert failure["line"] > 0
        assert failure["column"] > 0
        assert failure["diagnostic"]
