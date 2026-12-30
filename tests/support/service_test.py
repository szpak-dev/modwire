import subprocess
import sys
from collections.abc import Mapping
from functools import cached_property
from pathlib import Path

import pytest

from modwire.application import ModwireApplication, ScanPolicy

from .base_test import BaseTestCase
from .native_source import NativeSource


class ServiceTestCase(BaseTestCase):
    @pytest.fixture(scope="module", params=("python", "typescript", "php", "java", "ruby"))
    def native_language(self, request: pytest.FixtureRequest) -> str:
        return request.param

    @pytest.fixture(scope="module")
    def native_source(self, native_language: str) -> NativeSource:
        language = native_language
        fixtures = self.repository / "tests/fixtures"
        lifecycle = fixtures / "extraction_lifecycle" / language
        edits = fixtures / "cache_edits" / language
        (valid,) = (lifecycle / "valid").glob("*.*")
        (before,) = (edits / "before/src").glob("*.*")
        return NativeSource(
            language, valid, lifecycle / "invalid" / valid.name, before, edits / "after/src" / before.name
        )

    @cached_property
    def application(self) -> ModwireApplication:
        return ModwireApplication.create()

    def example_configuration(self):
        return self.application.configure({"shape": {"realms": [{"name": "example-source", "match": "src"}]}})

    def scan_policy(self) -> ScanPolicy:
        return ScanPolicy()

    def configured_scan_policy(self, excluded_patterns: tuple[str, ...], follow_symlinks: bool) -> ScanPolicy:
        return ScanPolicy(excluded_patterns=excluded_patterns, follow_symlinks=follow_symlinks)

    def failure_consumer(
        self,
        root: Path,
        language: str,
        environment: Mapping[str, str],
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            (
                sys.executable,
                str(self.repository / "tests/application/failure_consumer.py"),
                str(root),
                language,
            ),
            cwd=self.workspace,
            env=environment,
            capture_output=True,
            check=False,
            text=True,
        )
