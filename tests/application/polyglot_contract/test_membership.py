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
    def test_deleted_member_and_changed_owner_change_native_assessments(self, native_language: str) -> None:
        root = self.copy_structural_sources()
        if native_language != "ruby":
            language = LanguageId(native_language)
            binding = self.structural_binding(native_language)
            name = {"java": "Example.java", "php": "Example.php", "python": "example.py", "typescript": "example.ts"}[
                native_language
            ]
            relative = f"{native_language}/src/{name}"
            source = root / relative
            before = self.application.generate_map(native_language, root, self.contract.binding_policy(binding))
            subject = f"{relative}:C04:properties"
            assert next(
                item
                for item in self.contract.evaluate_binding(self.application, language, before, binding)
                if item.subject == subject
            ).satisfied
            mutation = self.repository / "tests/fixtures/matrix_attacks" / f"missing_{native_language}_property" / name
            shutil.copyfile(mutation, source)
            after = self.application.generate_map(native_language, root, self.contract.binding_policy(binding))
            assert any(
                item.subject == subject and Discrepancy.MISSING in item.discrepancies
                for item in self.contract.evaluate_binding(self.application, language, after, binding)
            )
            return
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

    def test_matrix_rejects_swapped_exact_owners_with_the_same_qualified_name(self, native_language: str) -> None:
        language = LanguageId(native_language)
        binding = self.structural_binding(language.value)
        original = self.application.generate_map(
            language.value, str(self.contract.binding_root(binding)), self.contract.binding_policy(binding)
        )
        if native_language == "ruby":
            source = original.extraction.files["ruby/src/example.rb"]
            first, second = (item for item in source.declarations if item.name == "ExampleOwner")
            first_method = next(item for item in first.methods if item.name == "initialize")
            second_method = next(item for item in second.methods if item.name == "example_reopened")
        else:
            source = next(
                source
                for path, source in original.extraction.files.items()
                if path.startswith(native_language + "/src/") and path.lower().split("/")[-1].startswith("example.")
            )
            first = next(d for d in source.declarations if d.name.split(".")[-1] == "ExampleOwner")
            second = next(d for d in source.declarations if d.name.split(".")[-1] == "ExampleOther")
            name = "example_method" if native_language == "python" else "exampleMethod"
            first_method = next(m for m in first.methods if m.name == name)
            second_method = next(m for m in second.methods if m.name == name)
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
        (("python", "None"), ("typescript", "undefined"), ("php", "int"), ("java", "String"), ("ruby", "")),
    )
    def test_structured_type_claim_rejects_a_changed_member_and_recovers(self, language: str, member: str) -> None:
        scenario_name = "untyped-parameter" if language == "ruby" else "type-reference-grammar-boundary"
        scenario = next(
            scenario
            for candidate, scenario in self.contract.scenario_cases()
            if candidate.value == language and scenario.name.value == scenario_name
        )
        code_map = self.application.generate_map(
            language,
            str(self.contract.fixture_root(LanguageId(language), scenario.fixture)),
            self.scan_policy(),
        )
        original = code_map.to_json()
        if language == "ruby":
            source = code_map.extraction.files["src/type_reference_cases.rb"]
            (function,) = source.functions
            assert function.name == "example_types"
            assert [item.type.root.form.kind.value for item in function.parameters] == ["absent", "absent"]
            assert all(result.satisfied for result in self.contract.evaluate_scenario(code_map, scenario))
            return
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
