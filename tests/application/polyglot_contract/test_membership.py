import shutil

import pytest

from modwire.application import (
    CodeMap,
)

from ...support.code_map_fixture.discrepancy import Discrepancy
from ...support.code_map_fixture.language_capability_matrix.values.enums.observation_kind import ObservationKind
from ...support.code_map_fixture.language_capability_matrix.values.names.language_id import LanguageId
from .base import PolyglotContractCase


class TestMembership(PolyglotContractCase):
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
