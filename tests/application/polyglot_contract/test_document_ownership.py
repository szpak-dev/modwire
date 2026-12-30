import json
import platform
import shutil
from collections.abc import Callable

import pytest
from pydantic import ValidationError

from modwire.application import CodeMap, ScanPolicy

from ...support.code_map_fixture.claim_result import ClaimResult
from ...support.code_map_fixture.conclusion import Conclusion
from ...support.code_map_fixture.discrepancy import Discrepancy
from ...support.code_map_fixture.fixture_contract import PolyglotFixtureContract
from ...support.code_map_fixture.fixture_contract_error import FixtureContractError
from ...support.code_map_fixture.matrix_report import ExtractionMatrixReport
from ...support.extraction_matrix import ExtractionMatrixCommand
from .base import PolyglotContractCase


class TestDocumentOwnership(PolyglotContractCase):
    def test_document_inventory_attacks_are_rejected_before_the_complete_graph_recovers(self) -> None:
        self.copy_contract_documents()
        pair = next(iter(self.contract.matrix.index.languages.values()))
        source = self.repository / pair.contract.value
        target = self.workspace / pair.contract.value

        target.unlink()
        with pytest.raises(FixtureContractError, match="language document inventory mismatch"):
            PolyglotFixtureContract(self.workspace)
        shutil.copyfile(source, target)

        attack = target.parent / "attack.yaml"
        attack.write_text(self.fixture_source("behavioral/configuration/invalid_language.yaml"), encoding="utf-8")
        with pytest.raises(FixtureContractError, match="language document inventory mismatch"):
            PolyglotFixtureContract(self.workspace)
        attack.unlink()

        target.unlink()
        target.mkdir()
        with pytest.raises(FixtureContractError, match="language document inventory mismatch"):
            PolyglotFixtureContract(self.workspace)
        target.rmdir()
        shutil.copyfile(source, target)

        PolyglotFixtureContract(self.workspace)

    def test_strict_document_attacks_are_rejected_before_the_original_contract_recovers(self) -> None:
        self.copy_contract_documents()
        index = self.workspace / "language-capabilities.yaml"
        original_index = index.read_text(encoding="utf-8")
        index.write_text(original_index.replace("schema_version: 2", "schema_version: 3", 1), encoding="utf-8")

        with pytest.raises(ValidationError, match="schema_version"):
            PolyglotFixtureContract(self.workspace)

        index.write_text(original_index, encoding="utf-8")
        pair = next(iter(self.contract.matrix.index.languages.values()))
        contract_path = self.workspace / pair.contract.value
        original_contract = contract_path.read_text(encoding="utf-8")
        contract_path.write_text(
            original_contract + self.fixture_source("behavioral/configuration/unexpected_field.yaml.fragment"),
            encoding="utf-8",
        )

        with pytest.raises(ValidationError, match="extra_forbidden"):
            PolyglotFixtureContract(self.workspace)

        contract_path.write_text(original_contract, encoding="utf-8")
        language, bundle = next(iter(self.contract.matrix.languages.items()))
        pair = self.contract.matrix.index.languages[language]
        contract_path = self.workspace / pair.contract.value
        original_contract = contract_path.read_text(encoding="utf-8")
        major = bundle.contract.runtime.version.major
        contract_path.write_text(
            original_contract.replace(f"major: {major}", f'major: "{major}"', 1),
            encoding="utf-8",
        )

        with pytest.raises(ValidationError, match="int_type"):
            PolyglotFixtureContract(self.workspace)

        contract_path.write_text(
            original_contract.replace("state: present", "state: unsupported", 1),
            encoding="utf-8",
        )
        with pytest.raises(ValidationError, match="unsupported claim state requires a type-slot observation"):
            PolyglotFixtureContract(self.workspace)

        contract_path.write_text(original_contract, encoding="utf-8")
        PolyglotFixtureContract(self.workspace)

    def test_shared_model_limitation_rejects_case_overrides_and_has_one_owner(
        self, matrix_scan: Callable[[str, str, ScanPolicy], CodeMap]
    ) -> None:
        self.copy_matrix_repository()
        output = self.workspace / "matrix.json"
        command = ExtractionMatrixCommand(self.application)
        for language in self.application.supported_languages():
            root = self.workspace / "language-capabilities/scenarios/structural" / language / "src"
            (source,) = root.glob("[eE]xample.*.json")
            original = source.read_text()
            invalid = json.loads(original)
            name = "type_parameters" if language == "python" else "property_origin"
            assert name in invalid["gaps"]
            invalid["gaps"][name] = {"owner_issue": 999}
            source.write_text(json.dumps(invalid))
            assert command.run((str(self.workspace), str(output))) == 2
            failure = ClaimResult.model_validate_json(output.read_text())
            assert failure.discrepancies == (Discrepancy.INVALID_EVIDENCE,)
            source.write_text(original)

        catalogue = self.workspace / "language-capabilities/scenarios/catalog.yaml"
        catalogue.write_text(catalogue.read_text().replace("owner_issue: 106", "owner_issue: 999"))
        status = command.run_with_scan((str(self.workspace), str(output)), matrix_scan)
        report = ExtractionMatrixReport.model_validate_json(output.read_text())
        host = platform.python_version()
        failures = [
            (language.value, case.value, item)
            for language, cases in report.results.items()
            for case, items in cases.items()
            for item in items
            if not item.satisfied
        ]
        if host == self.matrix_python:
            assert status == 0 and report.conforms and not failures
        else:
            assert status == 1 and not report.conforms
            assert failures == [
                (
                    "python",
                    "runtime",
                    ClaimResult(
                        subject="python:version_mismatch",
                        expected=self.matrix_python,
                        actual=host,
                        discrepancies=(Discrepancy.INVALID_EVIDENCE,),
                        conclusions=(Conclusion.PROVENANCE,),
                        owner_issue=84,
                    ),
                )
            ]
        findings = tuple(
            result
            for cases in report.results.values()
            for results in cases.values()
            for result in results
            if result.subject.endswith(":type_parameters")
        )
        assert len(findings) == 3
        assert all(result.owner_issue == 999 for result in findings)

    def test_every_owned_fixture_inventory_is_exactly_declared_by_the_matrix(self) -> None:
        self.contract.validate_inventories()
