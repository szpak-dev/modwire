import shutil
from collections.abc import Callable

import pytest
from pydantic import ValidationError

from modwire.application import CodeMap, ScanPolicy

from ...support.code_map_fixture.discrepancy import Discrepancy
from ...support.code_map_fixture.fixture_contract import PolyglotFixtureContract
from ...support.code_map_fixture.language_capability_matrix.values.names.language_id import LanguageId
from ...support.code_map_fixture.language_capability_matrix.values.names.scenario_id import ScenarioId
from ...support.code_map_fixture.runtime_contract_error import RuntimeContractError
from ...support.native_source import NativeSource
from .base import PolyglotContractCase


class TestExtractionFailures(PolyglotContractCase):
    def test_failed_extraction_keeps_other_native_evidence_available(
        self, native_source: NativeSource, matrix_scan: Callable[[str, str, ScanPolicy], CodeMap]
    ) -> None:
        self.copy_matrix_repository()
        language_id = LanguageId(native_source.language)
        root = self.workspace / "tests/fixtures/structural_fidelity" / native_source.language / "src"
        source = root / ("Example" if native_source.language in ("php", "java") else "example")
        shutil.copyfile(native_source.invalid, source.with_suffix(native_source.suffix))
        report = PolyglotFixtureContract(self.workspace).assess(self.application, "test", "test", matrix_scan)

        assert not report.conforms and not report.regression_passes
        failure = report.results[language_id][ScenarioId("structural")]
        assert len(failure) == 1 and failure[0].discrepancies == (Discrepancy.EXTRACTION_FAILURE,)
        assert "source_parse" in failure[0].subject
        assert ScenarioId("structural") not in report.observations[language_id]
        assert all(
            ScenarioId("structural") in observations
            for language, observations in report.observations.items()
            if language != language_id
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
