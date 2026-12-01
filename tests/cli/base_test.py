import os
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path

from ..support.service_test import ServiceTestCase


class CliTestCase(ServiceTestCase):
    def run_cli(self, arguments: tuple[str, ...]) -> subprocess.CompletedProcess[str]:
        return self.run_cli_with_environment(arguments, os.environ)

    def run_cli_with_environment(
        self, arguments: tuple[str, ...], environment: Mapping[str, str]
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(Path(sys.executable).with_name("modwire")), *arguments],
            cwd=self.workspace,
            env=environment,
            check=False,
            capture_output=True,
            text=True,
        )

    def write_project(self, function_limit: int) -> None:
        self.write_files(
            {
                "src/example.py": self.fixture_source("behavioral/cli/base_test/example_1.py"),
                ".modwire/architecture.yaml": (
                    self.fixture_source("behavioral/cli/base_test/architecture.yaml.template").replace(
                        "@FUNCTION_LIMIT@", str(function_limit)
                    )
                ),
            }
        )
