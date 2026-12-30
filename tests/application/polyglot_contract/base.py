import platform
import shutil
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from modwire.application import CodeMap, ScanPolicy

from ...support.code_map_fixture.fixture_contract import PolyglotFixtureContract
from ...support.code_map_fixture.language_capability_matrix.oracle.binding import LanguageScenarioBinding
from ...support.code_map_fixture.language_capability_matrix.values.names.language_id import LanguageId
from ...support.code_map_fixture.language_capability_matrix.values.names.scenario_id import ScenarioId
from ...support.code_map_fixture.matrix_report import ExtractionMatrixReport
from ...support.extraction_matrix import ExtractionMatrixCommand
from ..base_test import ApplicationTestCase
from .native_fixture_maps import NativeFixtureMaps


class PolyglotContractCase(ApplicationTestCase):
    contract = PolyglotFixtureContract(ApplicationTestCase.repository)
    matrix_python = contract.matrix.languages[LanguageId("python")].contract.runtime.version.text()

    def generate_native_report(self, output: Path) -> None:
        arguments = (str(self.repository), str(output))
        if platform.python_version() == self.matrix_python:
            assert ExtractionMatrixCommand(self.application).run(arguments) == 0
        else:
            subprocess.run(
                (
                    "uv",
                    "run",
                    "--isolated",
                    "--locked",
                    "--no-dev",
                    "--python",
                    self.matrix_python,
                    "python",
                    "-m",
                    "tests.support.extraction_matrix",
                    *arguments,
                ),
                cwd=self.repository,
                check=True,
            )

    @pytest.fixture(scope="session")
    def native_report(self, tmp_path_factory: pytest.TempPathFactory, worker_id: str) -> ExtractionMatrixReport:
        base = tmp_path_factory.getbasetemp()
        directory = base if worker_id == "master" else base.parent
        target = directory / "example-matrix.json"
        lock = target.with_suffix(".lock")
        deadline = time.monotonic() + 300
        while not target.is_file():
            try:
                lock.mkdir()
            except FileExistsError:
                if time.monotonic() >= deadline:
                    pytest.fail("Timed out waiting for the session's native matrix")
                time.sleep(0.1)
                continue
            try:
                if not target.is_file():
                    with TemporaryDirectory(dir=base) as temporary:
                        output = Path(temporary) / "matrix.json"
                        self.generate_native_report(output)
                        output.replace(target)
            finally:
                lock.rmdir()
        return ExtractionMatrixReport.model_validate_json(target.read_bytes())

    @pytest.fixture(scope="session")
    def matrix_scan(self, native_report: ExtractionMatrixReport) -> Callable[[str, str, ScanPolicy], CodeMap]:
        return NativeFixtureMaps(self.application, self.contract, native_report).capture

    def structural_binding(self, language: str) -> LanguageScenarioBinding:
        return next(
            binding
            for candidate, binding in self.contract.scenario_bindings()
            if candidate.value == language and binding.scenario == ScenarioId("structural")
        )

    def copy_structural_sources(self) -> Path:
        root = self.workspace / "structural"
        shutil.copytree(self.repository / "tests/fixtures/structural_fidelity", root)
        return root

    def copy_matrix_repository(self) -> None:
        self.copy_contract_documents()
        for collection in self.contract.matrix.index.fixture_collections:
            shutil.copytree(self.repository / collection.root.value, self.workspace / collection.root.value)

    def copy_contract_documents(self) -> None:
        shutil.copyfile(
            self.repository / "language-capabilities.yaml",
            self.workspace / "language-capabilities.yaml",
        )
        shutil.copytree(
            self.repository / "language-capabilities",
            self.workspace / "language-capabilities",
        )
