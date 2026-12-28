from modwire.application import (
    CapabilityStatus,
    CodeMap,
    InventoryCoverage,
    InventoryStatus,
    RelationshipCoverage,
    RelationshipFamily,
)

from ...support.code_map_fixture.conclusion import Conclusion
from ...support.code_map_fixture.discrepancy import Discrepancy
from ...support.code_map_fixture.language_capability_matrix.oracle.documents.catalog import ScenarioCatalogDocument
from ...support.code_map_fixture.language_capability_matrix.oracle.documents.language_applicability import (
    LanguageApplicability,
)
from ...support.code_map_fixture.language_capability_matrix.reader import LanguageCapabilityMatrixReader
from ...support.code_map_fixture.language_capability_matrix.values.names.language_id import LanguageId
from ...support.code_map_fixture.language_capability_matrix.values.names.scenario_id import ScenarioId
from ...support.code_map_fixture.matrix_report import ExtractionMatrixReport
from ...support.extraction_matrix import ExtractionMatrixCommand
from .base import PolyglotContractCase


class TestCompleteness(PolyglotContractCase):
    def test_non_applicable_obligation_cannot_hide_conflicting_findings(self) -> None:
        self.copy_matrix_repository()
        catalogue = self.workspace / "language-capabilities/scenarios/catalog.yaml"
        document = LanguageCapabilityMatrixReader().read_document(catalogue, ScenarioCatalogDocument)
        python = LanguageId("python")
        document.obligations[Conclusion.COMPLETENESS].languages[python] = LanguageApplicability(
            applicable=False,
            reason="Example obligation is outside the selected scope.",
            evidence=(),
        )
        catalogue.write_text(document.model_dump_json())
        output = self.workspace / "matrix.json"
        assert ExtractionMatrixCommand(self.application).run((str(self.workspace), str(output))) == 1
        report = ExtractionMatrixReport.model_validate_json(output.read_text())
        assert not report.conforms and not report.regression_passes
        conflict = report.results[python][ScenarioId("obligation-C11")]
        assert conflict[0].discrepancies == (Discrepancy.INVALID_EVIDENCE,)
        row = next(line for line in report.table().splitlines() if line.startswith("| C11 |"))
        assert "invalid_evidence" in row.split("|")[2]
        assert "N/A" not in row.split("|")[2]

    def test_incomplete_local_inventory_cannot_support_a_complete_producer_claim(self) -> None:
        language = LanguageId("python")
        binding = self.structural_binding(language.value)
        actual = self.application.generate_map(
            language.value, str(self.contract.binding_root(binding)), self.contract.binding_policy(binding)
        )
        receiver = actual.extraction.files["python/src/receiver_context.py"]
        assert any(declaration.inventory.properties.limitations for declaration in receiver.declarations)
        assert not any(
            Discrepancy.FALSE_COMPLETENESS in result.discrepancies
            for result in self.contract.evaluate_binding(self.application, language, actual, binding)
        )
        published = next(
            item for item in actual.producer.relationship_capabilities if item.family is RelationshipFamily.MEMBER
        )
        overclaim = RelationshipCoverage(
            family=published.family,
            evidence_requirements=published.evidence_requirements,
            semantics=published.semantics,
            semantics_explanation=published.semantics_explanation,
            inventory=CapabilityStatus.SUPPORTED,
            inventory_explanation=published.inventory_explanation,
        )
        payload = actual.model_dump_json().replace(published.model_dump_json(), overclaim.model_dump_json(), 1)
        findings = self.contract.evaluate_binding(
            self.application, language, CodeMap.model_validate_json(payload), binding
        )
        assert any(Discrepancy.FALSE_COMPLETENESS in result.discrepancies for result in findings)

    def test_local_inventory_limitations_cannot_be_erased(self) -> None:
        language = LanguageId("ruby")
        binding = self.structural_binding(language.value)
        actual = self.application.generate_map(
            language.value, str(self.contract.binding_root(binding)), self.contract.binding_policy(binding)
        )
        files = dict(actual.extraction.files)
        source = files["ruby_ownership/src/generated_receiver.rb"]
        assert source.inventory.values.status is InventoryStatus.INCOMPLETE
        assert source.inventory.values.limitations
        assert not any(
            result.subject == f"{source.file_id}:C11:file inventories" and result.discrepancies
            for result in self.contract.evaluate_binding(self.application, language, actual, binding)
        )
        files[source.file_id] = source.model_copy(
            update={
                "inventory": source.inventory.model_copy(
                    update={"values": InventoryCoverage(status=InventoryStatus.COMPLETE, limitations=())}
                )
            }
        )
        changed = actual.model_copy(update={"extraction": actual.extraction.model_copy(update={"files": files})})
        changed = CodeMap.model_validate_json(changed.to_json())
        findings = self.contract.evaluate_binding(self.application, language, changed, binding)
        assert any(
            result.subject == f"{source.file_id}:C11:file inventories"
            and Discrepancy.FALSE_COMPLETENESS in result.discrepancies
            for result in findings
        )
