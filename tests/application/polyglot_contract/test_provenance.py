from ...support.code_map_fixture.discrepancy import Discrepancy
from ...support.code_map_fixture.language_capability_matrix.values.names.scenario_id import ScenarioId
from ...support.code_map_fixture.matrix_report import ExtractionMatrixReport
from ...support.extraction_matrix import ExtractionMatrixCommand
from .base import PolyglotContractCase


class TestProvenance(PolyglotContractCase):
    def test_matrix_report_retains_five_language_gaps_and_native_provenance(self) -> None:
        output = self.workspace / "matrix.json"
        assert ExtractionMatrixCommand(self.application).run((str(self.repository), str(output))) == 1
        report = ExtractionMatrixReport.model_validate_json(output.read_text())

        assert not report.conforms and not report.regression_passes
        assert set(report.results) == set(self.contract.matrix.languages)
        assert {
            source
            for maps in report.observations.values()
            for source in maps[ScenarioId("structural")].extraction.files
        } == set(self.contract.matrix.catalog.scenarios[ScenarioId("structural")].sources)
        assert all(
            result.expected and result.actual and result.owner_issue > 0
            for scenarios in report.results.values()
            for results in scenarios.values()
            for result in results
        )
        structural_failures = [
            (language.value, result.subject, result.expected, result.actual)
            for language, scenarios in report.results.items()
            for result in scenarios[ScenarioId("structural")]
            if result.owner_issue in (81, 104) and not result.satisfied
        ]
        assert not structural_failures
        assert all(
            any(Discrepancy.MODEL_GAP in result.discrepancies for result in scenarios[ScenarioId("structural")])
            for scenarios in report.results.values()
        )
        assert "N/A" in report.table() and "Conformance: FAIL" in report.table()
