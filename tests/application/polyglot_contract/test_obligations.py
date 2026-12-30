from collections.abc import Callable

from pydantic import TypeAdapter

from modwire.application import (
    CodeMap,
    FactCapability,
    RelationshipFamily,
    ScanPolicy,
)

from ...support.code_map_fixture.conclusion import Conclusion
from ...support.code_map_fixture.discrepancy import Discrepancy
from ...support.code_map_fixture.language_capability_matrix.oracle.documents.catalog import ScenarioCatalogDocument
from ...support.code_map_fixture.language_capability_matrix.oracle.documents.language_applicability import (
    LanguageApplicability,
)
from ...support.code_map_fixture.language_capability_matrix.oracle.scenario_kind import ScenarioKind
from ...support.code_map_fixture.language_capability_matrix.oracle.structural_requirement import StructuralRequirement
from ...support.code_map_fixture.language_capability_matrix.reader import LanguageCapabilityMatrixReader
from ...support.code_map_fixture.language_capability_matrix.values.enums.observation_kind import ObservationKind
from ...support.code_map_fixture.language_capability_matrix.values.names.identifier import Identifier
from ...support.code_map_fixture.language_capability_matrix.values.names.scenario_id import ScenarioId
from ...support.code_map_fixture.matrix_report import ExtractionMatrixReport
from ...support.extraction_matrix import ExtractionMatrixCommand
from .base import PolyglotContractCase


class TestObligations(PolyglotContractCase):
    def test_removed_evidence_cannot_be_replaced_by_unrelated_passing_scenarios(
        self, matrix_scan: Callable[[str, str, ScanPolicy], CodeMap]
    ) -> None:
        self.copy_matrix_repository()
        catalogue = self.workspace / "language-capabilities/scenarios/catalog.yaml"
        document = LanguageCapabilityMatrixReader().read_document(catalogue, ScenarioCatalogDocument)
        removed = tuple(
            name for name, gap in document.model_gaps.items() if gap.conclusion is Conclusion.TYPE_DECLARATIONS
        )
        for name in removed:
            del document.model_gaps[name]
        declarations = document.obligations[Conclusion.DECLARATIONS].languages
        for language, applicability in declarations.items():
            declarations[language] = LanguageApplicability(
                applicable=True,
                reason=applicability.reason,
                evidence=(*applicability.evidence, ScenarioId("extensions")),
            )
        catalogue.write_text(document.model_dump_json())
        scenario = ScenarioId("structural")
        expected = self.contract.matrix.catalog.expected[scenario].root
        assert expected.kind is ScenarioKind.SOURCE_FACTS
        adapter = TypeAdapter(dict[Identifier, StructuralRequirement])
        for source, expectation in expected.sources.items():
            path = self.workspace / self.contract.matrix.catalog.source_documents[scenario][source].value
            gaps = {name: requirement for name, requirement in expectation.gaps.items() if name not in removed}
            path.write_text(
                expectation.model_dump_json().replace(
                    '"gaps":' + adapter.dump_json(expectation.gaps).decode(),
                    '"gaps":' + adapter.dump_json(gaps).decode(),
                    1,
                )
            )

        output = self.workspace / "matrix.json"
        assert (
            ExtractionMatrixCommand(self.application).run_with_scan((str(self.workspace), str(output)), matrix_scan)
            == 1
        )
        report = ExtractionMatrixReport.model_validate_json(output.read_text())
        assert not report.conforms and not report.regression_passes
        assert next(line for line in report.table().splitlines() if line.startswith("| C08 |")) == (
            "| C08 | unassessed | unassessed | N/A | unassessed | N/A |"
        )
        for language in declarations:
            missing = report.results[language][ScenarioId("obligation-C02")]
            assert missing[0].discrepancies == (Discrepancy.UNASSESSED,)
            assert missing[0].actual == '["extensions"]'

    def test_type_slot_presence_never_accepts_absent_or_unsupported_types(
        self, matrix_scan: Callable[[str, str, ScanPolicy], CodeMap]
    ) -> None:
        for language, scenario in self.contract.scenario_cases():
            for wrapped in scenario.claims:
                claim = wrapped.root
                if claim.observation.root.kind is not ObservationKind.TYPE_SLOT or claim.state is claim.state.PRESENT:
                    continue
                code_map = matrix_scan(
                    language.value, str(self.contract.fixture_root(language, scenario.fixture)), self.scan_policy()
                )
                present = claim.model_copy(update={"state": claim.state.PRESENT})
                attacked = scenario.model_copy(update={"claims": (wrapped.model_copy(update={"root": present}),)})
                assert not self.contract.evaluate_scenario(code_map, attacked)[0].satisfied

    def test_matrix_exactly_covers_the_public_language_and_capability_vocabularies(self) -> None:
        self.contract.validate_runtime_bindings(self.application)
        languages = tuple(language.value for language in self.contract.matrix.languages)

        assert languages == self.application.supported_languages()
        assert len(self.contract.capability_cases()) == len(languages) * len(FactCapability)
        assert len(self.contract.relationship_cases()) == len(languages) * len(RelationshipFamily)
        assert {
            (language.value, capability) for language, capability, _expectation in self.contract.capability_cases()
        } == {(language, capability) for language in languages for capability in FactCapability}
        assert {
            (language.value, relationship)
            for language, relationship, _expectation in self.contract.relationship_cases()
        } == {(language, relationship) for language in languages for relationship in RelationshipFamily}
