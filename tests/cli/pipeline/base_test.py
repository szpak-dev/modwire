from pathlib import Path

from ..base_test import CliTestCase


class NativeExtractionTestCase(CliTestCase):
    def fixture_root(self, language: str) -> Path:
        return self.repository / "tests/fixtures/code_map/reference_shop/languages" / language

    def extract_project(self, language: str):
        return self.application.generate_map(language, self.workspace, self.scan_policy())

    def fixture_map(self, language: str):
        return self.application.generate_queryable_map(
            language,
            self.fixture_root(language),
            self.configured_scan_policy(("ignored/**",), False),
        )
