import shutil
from pathlib import Path

from ...support.code_map_fixture.fixture_contract import PolyglotFixtureContract
from ...support.code_map_fixture.language_capability_matrix.oracle.binding import LanguageScenarioBinding
from ...support.code_map_fixture.language_capability_matrix.values.names.scenario_id import ScenarioId
from ..base_test import ApplicationTestCase


class PolyglotContractCase(ApplicationTestCase):
    contract = PolyglotFixtureContract(ApplicationTestCase.repository)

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
