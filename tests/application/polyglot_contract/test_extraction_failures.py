import shutil

import pytest
from pydantic import ValidationError

from ...support.code_map_fixture.discrepancy import Discrepancy
from ...support.code_map_fixture.fixture_contract import PolyglotFixtureContract
from ...support.code_map_fixture.language_capability_matrix.values.names.language_id import LanguageId
from ...support.code_map_fixture.language_capability_matrix.values.names.scenario_id import ScenarioId
from ...support.code_map_fixture.runtime_contract_error import RuntimeContractError
from .base import PolyglotContractCase


class TestExtractionFailures(PolyglotContractCase):
    def test_failed_extraction_keeps_other_native_evidence_available(self) -> None:
        self.copy_matrix_repository()
        source = self.workspace / "tests/fixtures/structural_fidelity/python/src/example.py"
        shutil.copyfile(self.repository / "tests/fixtures/command_transport/python/invalid/example_invalid.py", source)
        report = PolyglotFixtureContract(self.workspace).assess(self.application, "test", "test")

        assert not report.conforms and not report.regression_passes
        failure = report.results[LanguageId("python")][ScenarioId("structural")]
        assert len(failure) == 1 and failure[0].discrepancies == (Discrepancy.EXTRACTION_FAILURE,)
        assert "source_parse" in failure[0].subject
        assert ScenarioId("structural") not in report.observations[LanguageId("python")]
        assert all(
            ScenarioId("structural") in observations
            for language, observations in report.observations.items()
            if language != LanguageId("python")
        )

    def test_runtime_and_evidence_attacks_are_rejected_before_each_contract_recovers(self) -> None:
        self.copy_contract_documents()
        for language, bundle in self.contract.matrix.languages.items():
            pair = self.contract.matrix.index.languages[language]
            path = self.workspace / pair.contract.value
            original = path.read_text(encoding="utf-8")
            document = bundle.contract.model_dump_json()
            runtime = bundle.contract.runtime
            other = next(
                candidate.contract.runtime.runtime
                for candidate in self.contract.matrix.languages.values()
                if candidate.contract.runtime.runtime != runtime.runtime
            )
            path.write_text(
                document.replace(f'"runtime":"{runtime.runtime.value}"', f'"runtime":"{other.value}"', 1),
                encoding="utf-8",
            )
            with pytest.raises((RuntimeContractError, ValidationError)):
                PolyglotFixtureContract(self.workspace).validate_runtime_bindings(self.application)

            path.write_text(document.replace('"evidence":"supported"', '"evidence":"boundary"'), encoding="utf-8")
            with pytest.raises(ValidationError, match="lacks supported evidence"):
                PolyglotFixtureContract(self.workspace)

            if runtime.packages:
                package = runtime.packages[0].model_dump_json()
                path.write_text(
                    document.replace(f'"packages":[{package}]', f'"packages":[{package},{package}]', 1),
                    encoding="utf-8",
                )
                with pytest.raises(ValidationError, match="package identities contain duplicates"):
                    PolyglotFixtureContract(self.workspace)
            else:
                package = next(
                    package
                    for candidate in self.contract.matrix.languages.values()
                    for package in candidate.contract.runtime.packages
                ).model_dump_json()
                path.write_text(document.replace('"packages":[]', f'"packages":[{package}]', 1), encoding="utf-8")
                with pytest.raises(ValidationError, match="gem packages require the Ruby runtime"):
                    PolyglotFixtureContract(self.workspace)

            path.write_text(original, encoding="utf-8")
            PolyglotFixtureContract(self.workspace)
