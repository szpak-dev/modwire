import json
import shutil
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

from modwire.application import (
    CapabilityStatus,
    CodeMap,
    DeclarationFamily,
    FactCapability,
    InventoryCoverage,
    InventoryStatus,
    RelationshipCoverage,
    RelationshipFamily,
)

from ..support.code_map_fixture.claim_result import ClaimResult
from ..support.code_map_fixture.conclusion import Conclusion
from ..support.code_map_fixture.discrepancy import Discrepancy
from ..support.code_map_fixture.fixture_contract import PolyglotFixtureContract
from ..support.code_map_fixture.fixture_contract_error import FixtureContractError
from ..support.code_map_fixture.language_capability_matrix.oracle.binding import LanguageScenarioBinding
from ..support.code_map_fixture.language_capability_matrix.oracle.documents.catalog import ScenarioCatalogDocument
from ..support.code_map_fixture.language_capability_matrix.oracle.documents.language_applicability import (
    LanguageApplicability,
)
from ..support.code_map_fixture.language_capability_matrix.oracle.scenario_kind import ScenarioKind
from ..support.code_map_fixture.language_capability_matrix.reader import LanguageCapabilityMatrixReader
from ..support.code_map_fixture.language_capability_matrix.values.enums.observation_kind import ObservationKind
from ..support.code_map_fixture.language_capability_matrix.values.names.identifier import Identifier
from ..support.code_map_fixture.language_capability_matrix.values.names.language_id import LanguageId
from ..support.code_map_fixture.language_capability_matrix.values.names.scenario_id import ScenarioId
from ..support.code_map_fixture.matrix_report import ExtractionMatrixReport
from ..support.code_map_fixture.runtime_contract_error import RuntimeContractError
from ..support.extraction_matrix import ExtractionMatrixCommand
from .base_test import ApplicationTestCase


class TestPolyglotCodeMapContract(ApplicationTestCase):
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

    @pytest.mark.parametrize("language", ("python", "typescript", "php", "java", "ruby"))
    def test_snapshot_identity_distinguishes_unchanged_unrelated_and_shifted_sources(self, language: str) -> None:
        binding = self.structural_binding(language)
        root = self.copy_structural_sources()
        policy = self.contract.binding_policy(binding)
        original = self.application.generate_map(language, str(root), policy)
        repeated = self.application.generate_map(language, str(root), policy)
        assert original.extraction.files == repeated.extraction.files

        unrelated = self.repository / self.contract.matrix.languages[LanguageId(language)].contract.manifests.root.value
        shutil.copytree(unrelated / "no_calls", root / "unrelated")
        augmented = self.application.generate_map(language, str(root), policy)
        assert augmented.extraction.files_found > original.extraction.files_found
        assert all(augmented.extraction.files[key] == source for key, source in original.extraction.files.items())

        for key in original.extraction.files:
            shutil.copyfile(self.repository / "tests/fixtures/identity_edits/shifted" / key, root / key)
        shifted = self.application.generate_map(language, str(root), policy)
        for key, before in original.extraction.files.items():
            after = shifted.extraction.files[key]
            before_ids = tuple(identity for identity, _ in before.declaration_placements())
            after_ids = tuple(identity for identity, _ in after.declaration_placements())
            before_unresolved = {item.declaration_id for item in before.unresolved_methods}
            after_unresolved = {item.declaration_id for item in after.unresolved_methods}
            assert before_ids and set(before_ids).isdisjoint(after_ids)
            assert tuple(item.family for item in before_ids) == tuple(item.family for item in after_ids)
            assert tuple(
                item.qualified_name
                for item in before_ids
                if item.family not in (DeclarationFamily.CALLABLE, DeclarationFamily.SIGNATURE)
                and "<anonymous>" not in item.qualified_name
                and item not in before_unresolved
            ) == tuple(
                item.qualified_name
                for item in after_ids
                if item.family not in (DeclarationFamily.CALLABLE, DeclarationFamily.SIGNATURE)
                and "<anonymous>" not in item.qualified_name
                and item not in after_unresolved
            )
            assert tuple(item.name for item in before.unresolved_methods) == tuple(
                item.name for item in after.unresolved_methods
            )
            assert tuple(item.line_start + 1 for item in before.canonical_callables()) == tuple(
                item.line_start for item in after.canonical_callables()
            )
            assert tuple(
                (signature.kind, signature.line_start + 1, signature.line_end + 1)
                for declaration in before.declarations
                for signature in declaration.signatures
            ) == tuple(
                (signature.kind, signature.line_start, signature.line_end)
                for declaration in after.declarations
                for signature in declaration.signatures
            )

    @pytest.mark.parametrize("language", ("typescript", "java"))
    @pytest.mark.parametrize("variant", ("inserted", "reordered"))
    def test_overload_edits_do_not_claim_cross_revision_identity(self, language: str, variant: str) -> None:
        root = self.copy_structural_sources()
        binding = self.structural_binding(language)
        before = self.application.generate_map(language, str(root), self.contract.binding_policy(binding))
        shutil.copytree(
            self.repository / "tests/fixtures/identity_edits" / variant / language, root / language, dirs_exist_ok=True
        )
        after = self.application.generate_map(language, str(root), self.contract.binding_policy(binding))
        original = tuple(
            method
            for source in before.extraction.files.values()
            for method in source.canonical_callables()
            if method.qualified_name.endswith("ExampleOwner.exampleMethod")
        )
        changed = tuple(
            method
            for source in after.extraction.files.values()
            for method in source.canonical_callables()
            if method.qualified_name.endswith("ExampleOwner.exampleMethod")
        )
        assert len(changed) == len(original) + (1 if variant == "inserted" else 0)
        assert len({item.declaration_id for item in changed}) == len(changed)
        assert {item.declaration_id for item in original}.isdisjoint(item.declaration_id for item in changed)
        if variant == "reordered":
            assert original[0].parameters == changed[1].parameters
            assert original[1].parameters == changed[0].parameters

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

    def copy_matrix_repository(self) -> None:
        self.copy_contract_documents()
        for collection in self.contract.matrix.index.fixture_collections:
            shutil.copytree(self.repository / collection.root.value, self.workspace / collection.root.value)

    def test_shared_model_limitation_rejects_case_overrides_and_has_one_owner(self) -> None:
        self.copy_matrix_repository()
        source = self.workspace / "language-capabilities/scenarios/structural/python/src/example.py.json"
        original = source.read_text()
        invalid = json.loads(original)
        invalid["gaps"]["type_parameters"] = {"owner_issue": 999}
        source.write_text(json.dumps(invalid))
        output = self.workspace / "matrix.json"
        command = ExtractionMatrixCommand(self.application)
        assert command.run((str(self.workspace), str(output))) == 2
        failure = ClaimResult.model_validate_json(output.read_text())
        assert failure.discrepancies == (Discrepancy.INVALID_EVIDENCE,)
        source.write_text(original)

        catalogue = self.workspace / "language-capabilities/scenarios/catalog.yaml"
        catalogue.write_text(catalogue.read_text().replace("owner_issue: 106", "owner_issue: 999"))
        assert command.run((str(self.workspace), str(output))) == 1
        report = ExtractionMatrixReport.model_validate_json(output.read_text())
        findings = tuple(
            result
            for cases in report.results.values()
            for results in cases.values()
            for result in results
            if result.subject.endswith(":type_parameters")
        )
        assert len(findings) == 3
        assert all(result.owner_issue == 999 for result in findings)

    def test_removed_evidence_cannot_be_replaced_by_unrelated_passing_scenarios(self) -> None:
        self.copy_matrix_repository()
        catalogue = self.workspace / "language-capabilities/scenarios/catalog.yaml"
        document = LanguageCapabilityMatrixReader().read_document(catalogue, ScenarioCatalogDocument)
        removed = tuple(
            name for name, gap in document.model_gaps.items() if gap.conclusion is Conclusion.TYPE_DECLARATIONS
        )
        for name in removed:
            del document.model_gaps[name]
        python = LanguageId("python")
        applicability = document.obligations[Conclusion.DECLARATIONS].languages[python]
        document.obligations[Conclusion.DECLARATIONS].languages[python] = LanguageApplicability(
            applicable=True,
            reason=applicability.reason,
            evidence=(*applicability.evidence, ScenarioId("extensions")),
        )
        catalogue.write_text(document.model_dump_json())
        scenario = ScenarioId("structural")
        expected = self.contract.matrix.catalog.expected[scenario].root
        assert expected.kind is ScenarioKind.SOURCE_FACTS
        adapter = TypeAdapter(dict[Identifier, str])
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
        assert ExtractionMatrixCommand(self.application).run((str(self.workspace), str(output))) == 1
        report = ExtractionMatrixReport.model_validate_json(output.read_text())
        assert not report.conforms and not report.regression_passes
        assert next(line for line in report.table().splitlines() if line.startswith("| C08 |")) == (
            "| C08 | unassessed | unassessed | N/A | unassessed | N/A |"
        )
        missing = report.results[python][ScenarioId("obligation-C02")]
        assert missing[0].discrepancies == (Discrepancy.UNASSESSED,)
        assert missing[0].actual == '["extensions"]'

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

    def test_deleted_member_and_changed_owner_change_native_assessments(self) -> None:
        root = self.copy_structural_sources()
        java = LanguageId("java")
        binding = self.structural_binding(java.value)
        before = self.application.generate_map(java.value, str(root), self.contract.binding_policy(binding))
        before_results = self.contract.evaluate_binding(self.application, java, before, binding)
        property_result = next(
            result for result in before_results if result.subject == "java/src/Example.java:C04:properties"
        )
        assert property_result.satisfied

        source = root / "java/src/Example.java"
        shutil.copyfile(self.repository / "tests/fixtures/matrix_attacks/missing_java_property/Example.java", source)
        after = self.application.generate_map(java.value, str(root), self.contract.binding_policy(binding))
        assert any(
            result.subject == property_result.subject and Discrepancy.MISSING in result.discrepancies
            for result in self.contract.evaluate_binding(self.application, java, after, binding)
        )
        ruby = LanguageId("ruby")
        binding = self.structural_binding(ruby.value)
        before = self.application.generate_map(ruby.value, str(root), self.contract.binding_policy(binding))
        assert not any(
            Discrepancy.WRONG_OWNER in result.discrepancies
            for result in self.contract.evaluate_binding(self.application, ruby, before, binding)
        )
        source = root / "ruby_receivers/src/example.rb"
        shutil.copyfile(self.repository / "tests/fixtures/matrix_attacks/wrong_ruby_owner/example.rb", source)
        after = self.application.generate_map(ruby.value, str(root), self.contract.binding_policy(binding))
        assert any(
            Discrepancy.WRONG_OWNER in result.discrepancies
            for result in self.contract.evaluate_binding(self.application, ruby, after, binding)
        )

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

    def test_matrix_rejects_swapped_exact_owners_with_the_same_qualified_name(self) -> None:
        language = LanguageId("ruby")
        binding = self.structural_binding(language.value)
        original = self.application.generate_map(
            language.value, str(self.contract.binding_root(binding)), self.contract.binding_policy(binding)
        )
        source = original.extraction.files["ruby/src/example.rb"]
        first, second = (item for item in source.declarations if item.name == "ExampleOwner")
        first_method = next(item for item in first.methods if item.name == "initialize")
        second_method = next(item for item in second.methods if item.name == "example_reopened")
        assert first.declaration_id != second.declaration_id
        changed_first = first.model_copy(
            update={
                "methods": tuple(item for item in first.methods if item != first_method)
                + (second_method.model_copy(update={"owner_declaration_id": first.declaration_id}),)
            }
        )
        changed_second = second.model_copy(
            update={
                "methods": tuple(item for item in second.methods if item != second_method)
                + (first_method.model_copy(update={"owner_declaration_id": second.declaration_id}),)
            }
        )
        replacements = {first.declaration_id: changed_first, second.declaration_id: changed_second}
        declarations = tuple(
            replacements[item.declaration_id] if item.declaration_id in replacements else item
            for item in source.declarations
        )
        files = {**original.extraction.files, source.file_id: source.model_copy(update={"declarations": declarations})}
        changed = original.model_copy(update={"extraction": original.extraction.model_copy(update={"files": files})})
        changed = CodeMap.model_validate_json(changed.to_json())

        assert not any(
            result.owner_issue == 81 and result.discrepancies
            for result in self.contract.evaluate_binding(self.application, language, original, binding)
        )
        assert any(
            result.owner_issue == 81 and Discrepancy.WRONG_OWNER in result.discrepancies
            for result in self.contract.evaluate_binding(self.application, language, changed, binding)
        )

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

    def copy_contract_documents(self) -> None:
        shutil.copyfile(
            self.repository / "language-capabilities.yaml",
            self.workspace / "language-capabilities.yaml",
        )
        shutil.copytree(
            self.repository / "language-capabilities",
            self.workspace / "language-capabilities",
        )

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

    def test_type_slot_presence_never_accepts_absent_or_unsupported_types(self) -> None:
        for language, scenario in self.contract.scenario_cases():
            for wrapped in scenario.claims:
                claim = wrapped.root
                if claim.observation.root.kind is not ObservationKind.TYPE_SLOT or claim.state is claim.state.PRESENT:
                    continue
                code_map = self.application.generate_map(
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

    @pytest.mark.parametrize(
        ("language", "member"),
        (("python", "None"), ("typescript", "undefined"), ("php", "int"), ("java", "String")),
    )
    def test_structured_type_claim_rejects_a_changed_member_and_recovers(self, language: str, member: str) -> None:
        scenario = next(
            scenario
            for candidate, scenario in self.contract.scenario_cases()
            if candidate.value == language and scenario.name.value == "type-reference-grammar-boundary"
        )
        code_map = self.application.generate_map(
            language,
            str(self.contract.fixture_root(LanguageId(language), scenario.fixture)),
            self.scan_policy(),
        )
        original = code_map.to_json()
        changed = original.replace(f'"name": "{member}"', '"name": "ExampleWrongType"')
        assert changed != original
        attacked = CodeMap.model_validate_json(changed)
        results = self.contract.evaluate_scenario(attacked, scenario)
        assert not next(
            result
            for wrapped, result in zip(scenario.claims, results, strict=True)
            if wrapped.root.observation.root.kind is ObservationKind.TYPE_SLOT
            and wrapped.root.observation.root.role.value == "parameter"
            and wrapped.root.observation.root.position.root == 1
        ).satisfied
        assert all(result.satisfied for result in self.contract.evaluate_scenario(code_map, scenario))
        assert code_map.to_json() == original

    def test_every_owned_fixture_inventory_is_exactly_declared_by_the_matrix(self) -> None:
        self.contract.validate_inventories()

    def test_every_capability_and_relationship_claim_matches_public_extraction(self) -> None:
        extracted: dict[tuple[str, str], CodeMap] = {}

        for language, binding in self.contract.scenario_bindings():
            if self.contract.matrix.catalog.expected[binding.scenario].root.kind is ScenarioKind.SOURCE_FACTS:
                continue
            key = (language.value, binding.fixture.root.value.as_posix())
            extracted[key] = self.application.generate_map(
                language.value,
                str(self.contract.binding_root(binding)),
                self.contract.binding_policy(binding),
            )
            assert all(
                result.satisfied
                for result in self.contract.evaluate_binding(self.application, language, extracted[key], binding)
            ), f"{language.value}:{binding.scenario.value}"

        for language, scenario in self.contract.scenario_cases():
            key = (
                language.value,
                self.contract.fixture_root(language, scenario.fixture).relative_to(self.repository).as_posix(),
            )
            if key not in extracted:
                extracted[key] = self.application.generate_map(
                    language.value,
                    str(self.contract.fixture_root(language, scenario.fixture)),
                    self.scan_policy(),
                )
            results = self.contract.evaluate_scenario(extracted[key], scenario)
            for claim, result in zip(scenario.claims, results, strict=True):
                assert result.satisfied, f"{language.value}:{scenario.name.value}:{claim.model_dump_json()}"

    def test_every_published_producer_matches_the_registered_language_contract(self) -> None:
        extracted = {
            language: self.application.generate_map(
                language.value,
                str(self.repository / projection.fixture.root.value),
                self.configured_scan_policy(("ignored/**",), False),
            )
            for language, projection in self.contract.projection_cases()
        }

        for language, code_map in extracted.items():
            assert self.contract.evaluate_producer(self.application, language, code_map).satisfied, language.value

    def test_every_language_exactly_projects_to_the_common_reference_code_map(self) -> None:
        for language, projection in self.contract.projection_cases():
            actual = self.application.generate_map(
                language.value,
                str(self.repository / projection.fixture.root.value),
                self.configured_scan_policy(("ignored/**",), False),
            )

            assert (
                self.contract.project_reference(self.application, actual, projection)
                == self.contract.matrix.reference_code_map
            ), language.value

    @pytest.mark.parametrize("language", ("python", "typescript", "php", "java", "ruby"))
    def test_tuple_enum_native_matrix_matches_independent_expectations(self, language: str) -> None:
        binding = next(
            binding
            for candidate, binding in self.contract.scenario_bindings()
            if candidate.value == language and binding.scenario == ScenarioId("tuple-enum")
        )
        observed = self.application.generate_map(
            language, self.contract.binding_root(binding), self.contract.binding_policy(binding)
        )
        results = self.contract.evaluate_binding(self.application, LanguageId(language), observed, binding)
        assert results
        assert not [(item.subject, item.expected, item.actual) for item in results if not item.satisfied]
        expected = self.contract.matrix.catalog.expected[binding.scenario].root
        assert expected.kind is ScenarioKind.SOURCE_FACTS
        assert all(
            source.property_types and len(source.property_types) == len(source.attributes)
            for source in expected.sources.values()
        )
        for feature, supported in (
            ("fixed_tuples", {"python", "typescript"}),
            ("repeated_tuples", {"python", "typescript"}),
            ("enum_members", {"python", "typescript", "php", "java"}),
        ):
            applicability = expected.features[Identifier(feature)][LanguageId(language)]
            assert applicability.applicable == (language in supported)
            assert applicability.reason
            assert applicability.evidence == ((binding.scenario,) if language in supported else ())

    @pytest.mark.parametrize(
        "language, original, changed, subject",
        (
            ("python", "EXAMPLE_NONE = None", "EXAMPLE_NONE = 1", "EXAMPLE_NONE:type evidence"),
            ("python", "tuple[int, str]", "tuple[int, ...]", "example_fixed"),
            ("typescript", "EXAMPLE_STRING = 'example'", "EXAMPLE_STRING = 1", "EXAMPLE_STRING:type evidence"),
            ("typescript", "[number, string]", "[...number[]]", "example_fixed"),
        ),
    )
    def test_tuple_enum_matrix_rejects_source_semantic_changes_and_recovers(
        self, language: str, original: str, changed: str, subject: str
    ) -> None:
        binding = next(
            binding
            for candidate, binding in self.contract.scenario_bindings()
            if candidate.value == language and binding.scenario == ScenarioId("tuple-enum")
        )
        root = self.workspace / "example"
        shutil.copytree(self.contract.binding_root(binding), root)
        source = root / binding.fixture.sources[0].value
        content = source.read_text()
        assert original in content
        source.write_text(content.replace(original, changed))
        observed = self.application.generate_map(language, root, self.contract.binding_policy(binding))
        results = self.contract.evaluate_binding(self.application, LanguageId(language), observed, binding)
        assert any(subject in item.subject and not item.satisfied for item in results)
        source.write_text(content)
        recovered = self.application.generate_map(language, root, self.contract.binding_policy(binding))
        assert all(
            item.satisfied
            for item in self.contract.evaluate_binding(self.application, LanguageId(language), recovered, binding)
        )

    def test_tuple_enum_features_require_every_language_and_bound_evidence(self) -> None:
        self.copy_contract_documents()
        path = self.workspace / "language-capabilities/scenarios/tuple-enum/scenario.yaml"
        original = path.read_text()
        ruby = (
            ',\n      "ruby": {\n'
            '        "applicable": false,\n'
            '        "reason": "ruby has no native enum declaration; '
            'ordinary values must not acquire that interpretation.",\n'
            '        "evidence": []\n'
            "      }"
        )
        assert original.count(ruby) == 1
        for selected, replacement in (
            (ruby, ""),
            ('"tuple-enum"', '"structural"'),
            (ruby, ruby.replace('"evidence": []', '"evidence": ["tuple-enum"]')),
        ):
            assert selected in original
            path.write_text(original.replace(selected, replacement))
            with pytest.raises(FixtureContractError):
                PolyglotFixtureContract(self.workspace)
            path.write_text(original)
            PolyglotFixtureContract(self.workspace)
