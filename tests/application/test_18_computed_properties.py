import json
import shutil
from functools import cached_property

import pytest
from pydantic import ValidationError

from modwire.application import (
    CacheStage,
    CodeMap,
    CodeValidationError,
    CodeViolation,
    FileId,
    InventoryLocationKind,
    InventoryStatus,
    ModwireApplication,
    ScanPolicy,
    SourceBindingKind,
    SourceDeclaration,
    SourceMemberRelationKind,
    SourcePropertyOriginKind,
    SourceResolvedTarget,
    SourceTypeKind,
)

from ..support.code_map_fixture.fixture_contract import PolyglotFixtureContract
from ..support.code_map_fixture.language_capability_matrix.oracle.binding import LanguageScenarioBinding
from ..support.code_map_fixture.language_capability_matrix.oracle.scenario_kind import ScenarioKind
from ..support.code_map_fixture.language_capability_matrix.values.names.identifier import Identifier
from ..support.code_map_fixture.language_capability_matrix.values.names.language_id import LanguageId
from ..support.code_map_fixture.language_capability_matrix.values.names.scenario_id import ScenarioId
from .base_test import ApplicationTestCase


@pytest.fixture(scope="module")
def python_scenarios() -> CodeMap:
    root = ApplicationTestCase.repository / "tests/fixtures/computed_properties/python"
    result = ModwireApplication.create().generate_map("python", root, ScanPolicy())
    assert CodeMap.model_validate_json(result.to_json()) == result
    return result


@pytest.fixture(scope="module")
def property_map() -> CodeMap:
    root = ApplicationTestCase.repository / "tests/fixtures/code_map/computed_properties/python"
    return ModwireApplication.create().generate_map("python", root, ScanPolicy())


class TestComputedPropertyBoundaries(ApplicationTestCase):
    @cached_property
    def contract(self) -> PolyglotFixtureContract:
        return PolyglotFixtureContract(self.repository)

    def binding(self, language: str) -> LanguageScenarioBinding:
        return next(
            binding
            for candidate, binding in self.contract.scenario_bindings()
            if candidate.value == language and binding.scenario == ScenarioId("computed-properties")
        )

    def example_map(self, language: str) -> CodeMap:
        return self.application.generate_map(
            language,
            str(self.repository / "tests/fixtures/code_map/computed_properties" / language),
            self.scan_policy(),
        )

    def owner(self, code_map: CodeMap, name: str) -> SourceDeclaration:
        return next(
            declaration
            for source in code_map.extraction.files.values()
            for declaration in source.declarations
            if declaration.name == name
        )

    def copy_python_scenario(self, scenario: str) -> None:
        shutil.copyfile(
            self.repository / "tests/fixtures/computed_properties/python" / scenario,
            self.workspace / "example.py",
        )

    @pytest.mark.parametrize(
        "scenario",
        (
            "unknown",
            "wrapped_outer",
            "wrapped_inner",
            "called_cached",
            "called_property",
            "unbound_setter",
            "unbound_getter",
            "static_outer",
            "static_inner",
            "global_shadow",
            "class_shadow",
            "module_shadow",
            "builtin_shadow",
        ),
    )
    def test_unknown_shadowed_and_wrapped_decorators_keep_local_uncertainty(
        self, scenario: str, python_scenarios: CodeMap
    ) -> None:
        source = python_scenarios.extraction.files[FileId(f"attacks/{scenario}.py")]
        owner = next(item for item in source.declarations if item.name == "ExampleProperties")
        assert "example_value" not in {item.name for item in owner.properties}
        assert "example_sibling" in {item.name for item in owner.properties}
        method = next(item for item in owner.methods if item.name == "example_value")
        assert owner.inventory.properties.status is InventoryStatus.INCOMPLETE
        assert len(owner.inventory.properties.limitations) == 1
        location = owner.inventory.properties.limitations[0].location
        assert location.kind is InventoryLocationKind.SOURCE
        assert (location.start_line, location.end_line) == (method.line_start, method.line_end)
        relation = source.member_relations[0]
        assert relation.kind is SourceMemberRelationKind.PROPERTY_CANDIDATE
        assert relation.source_declaration_id == method.declaration_id
        assert relation.owner_declaration_id == owner.declaration_id
        assert relation.source_location == location
        empty = next(item for item in source.declarations if item.name == "ExampleEmpty")
        assert empty.inventory.properties.status is InventoryStatus.COMPLETE

    @pytest.mark.parametrize(
        "scenario",
        (
            "member_assigned",
            "member_deleted",
            "member_module_alias",
            "member_direct_alias",
            "member_annotated",
            "member_augmented",
            "member_destructured",
            "member_starred",
            "member_loop",
            "member_with",
            "member_list_comprehension",
            "member_set_comprehension",
            "member_dict_comprehension",
            "member_generator",
            "member_alias_rebound",
            "member_alias_reimported",
            "member_alias_assignment",
            "member_alias_chain",
            "member_global",
            "member_named_alias",
            "member_unpacked_alias",
            "member_long_alias_chain",
            "member_nonlocal",
            "member_global_alias",
            "member_global_import",
            "member_loop_alias",
            "member_conditional_alias",
            "member_boolean_alias",
            "member_global_rebinding",
            "member_global_reimport",
            "member_pattern_capture",
            "member_starred_rhs",
            "member_comprehension_output",
            "member_global_delete",
            "member_global_declaration",
            "member_mapping_capture",
            "member_subscript_alias",
            "member_subscript_receiver",
            "member_conditional_receiver",
            "member_nonlocal_chain",
            "member_nonlocal_global_middle",
            "member_target_named_alias",
            "member_annotated_target_alias",
        ),
    )
    def test_mutated_library_members_keep_method_local_uncertainty(
        self, scenario: str, python_scenarios: CodeMap
    ) -> None:
        source = python_scenarios.extraction.files[FileId(f"attacks/{scenario}.py")]
        owner = next(item for item in source.declarations if item.name == "ExampleProperties")
        assert {item.name for item in owner.properties} == {"example_sibling"}
        method = next(item for item in owner.methods if item.name == "example_value")
        assert owner.inventory.properties.status is InventoryStatus.INCOMPLETE
        assert any(
            limitation.location.kind is InventoryLocationKind.SOURCE
            and (limitation.location.start_line, limitation.location.end_line) == (method.line_start, method.line_end)
            for limitation in owner.inventory.properties.limitations
        )
        relations = source.member_relations
        assert len(relations) == 1
        assert relations[0].kind is SourceMemberRelationKind.PROPERTY_CANDIDATE
        assert relations[0].source_declaration_id == method.declaration_id
        assert relations[0].owner_declaration_id == owner.declaration_id
        assert (relations[0].source_location.start_line, relations[0].source_location.end_line) == (
            method.line_start,
            method.line_end,
        )

    @pytest.mark.parametrize("accessor", ("getter", "setter", "deleter"))
    @pytest.mark.parametrize("initial", ("cached_property", "property"))
    def test_rebound_or_cached_properties_do_not_grant_accessor_bindings(
        self, initial: str, accessor: str, python_scenarios: CodeMap
    ) -> None:
        source = python_scenarios.extraction.files[FileId(f"bindings/{initial}_{accessor}.py")]
        owner = source.declarations[0]
        assert owner.inventory.properties.status is InventoryStatus.INCOMPLETE
        assert source.member_relations[-1].kind is SourceMemberRelationKind.PROPERTY_CANDIDATE
        assert source.member_relations[-1].owner_declaration_id == owner.declaration_id
        assert all(relation.kind is not SourceMemberRelationKind.SETTER_OF for relation in source.member_relations)

    @pytest.mark.parametrize("relation_kind", ("property_candidate", "getter_of", "setter_of"))
    @pytest.mark.parametrize("attack", ("complete", "mislocated", "scope_only"))
    def test_public_map_rejects_erased_or_unrelated_completeness_evidence(
        self, property_map: CodeMap, relation_kind: str, attack: str
    ) -> None:
        original = property_map
        coverage = self.owner(original, "ExampleProperties").inventory.properties
        candidate = next(
            item
            for source in original.extraction.files.values()
            for item in source.member_relations
            if item.kind is SourceMemberRelationKind.PROPERTY_CANDIDATE
        )
        serialized = original.model_dump_json()
        if relation_kind != "property_candidate":
            accessor = {
                "kind": relation_kind,
                "source_declaration_id": candidate.model_dump(mode="json")["source_declaration_id"],
                "target": {"kind": "unresolved", "reason": candidate.reason.value},
            }
            serialized = serialized.replace(candidate.model_dump_json(), json.dumps(accessor), 1)
        assert CodeMap.model_validate_json(serialized)
        marker = coverage.model_dump_json()
        assert marker in serialized
        if attack == "complete":
            replacement = '{"status":"complete","limitations":[]}'
        elif attack == "mislocated":
            location = coverage.limitations[0].location
            replacement = marker.replace(location.model_dump_json(), '{"kind":"source","start_line":1,"end_line":1}')
        else:
            location = coverage.limitations[0].location
            replacement = marker.replace(location.model_dump_json(), '{"kind":"scope"}')
        with pytest.raises(CodeValidationError):
            CodeMap.model_validate_json(serialized.replace(marker, replacement, 1))
        assert CodeMap.model_validate_json(original.model_dump_json()) == original

    def test_public_map_rejects_resolved_property_candidate(self, property_map: CodeMap) -> None:
        original = property_map
        source = original.extraction.files[FileId("src/example.py")]
        candidate = next(
            item for item in source.member_relations if item.kind is SourceMemberRelationKind.PROPERTY_CANDIDATE
        )
        forged = candidate.model_dump(mode="json")
        forged["target"] = SourceResolvedTarget(
            declaration_id=source.declarations[0].properties[0].declaration_id
        ).model_dump(mode="json")
        serialized = original.model_dump_json()
        assert candidate.model_dump_json() in serialized
        with pytest.raises(ValidationError) as raised:
            CodeMap.model_validate_json(serialized.replace(candidate.model_dump_json(), json.dumps(forged), 1))
        assert any(
            error["type"] == "extra_forbidden" and error["loc"][-1] == "target" for error in raised.value.errors()
        )

    @pytest.mark.parametrize("attack", ("missing_member", "foreign_owner"))
    def test_partial_limitations_cannot_hide_other_unresolved_members(self, attack: str) -> None:
        self.copy_python_scenario("multiple_owners.py")
        original = self.application.generate_map("python", str(self.workspace), self.scan_policy())
        first = self.owner(original, "ExampleFirst").inventory.properties
        second = self.owner(original, "ExampleSecond").inventory.properties
        assert len(first.limitations) == 2
        assert len(second.limitations) == 1
        replacement = first.model_copy(
            update={"limitations": first.limitations[1:] if attack == "missing_member" else second.limitations}
        )
        serialized = original.model_dump_json()
        assert first.model_dump_json() in serialized
        with pytest.raises(CodeValidationError) as raised:
            CodeMap.model_validate_json(serialized.replace(first.model_dump_json(), replacement.model_dump_json(), 1))
        assert raised.value.violation is CodeViolation.INVALID_INVENTORY_SOURCE_RANGE
        assert self.owner(original, "ExampleEmpty").inventory.properties.status is InventoryStatus.COMPLETE
        assert CodeMap.model_validate_json(original.to_json()) == original

    def test_public_map_rejects_accessor_target_from_another_owner(self) -> None:
        self.copy_python_scenario("owners.py")
        original = self.application.generate_map("python", str(self.workspace), self.scan_policy())
        source = original.extraction.files[FileId("example.py")]
        relation = source.member_relations[0]
        other = self.owner(original, "ExampleSecond").properties[0]
        forged = relation.model_copy(update={"target": SourceResolvedTarget(declaration_id=other.declaration_id)})
        serialized = original.model_dump_json()
        assert relation.model_dump_json() in serialized
        with pytest.raises(CodeValidationError) as raised:
            CodeMap.model_validate_json(serialized.replace(relation.model_dump_json(), forged.model_dump_json(), 1))
        assert raised.value.violation is CodeViolation.INVALID_MEMBER_RELATION

    def test_cached_source_changes_deletion_and_recovery_preserve_completeness(self) -> None:
        self.copy_python_scenario("supported/direct.py")
        cache = self.cache_options("example-computed-recovery")
        first = self.application.generate_map_cached("python", str(self.workspace), self.scan_policy(), cache)
        self.copy_python_scenario("recovery.py")
        changed = ModwireApplication.create().generate_map_cached(
            "python", str(self.workspace), self.scan_policy(), cache
        )
        assert self.owner(changed, "ExampleProperties").inventory.properties.status is InventoryStatus.INCOMPLETE
        assert not self.owner(changed, "ExampleProperties").properties
        (self.workspace / "example.py").unlink()
        deleted = self.application.generate_map_cached("python", str(self.workspace), self.scan_policy(), cache)
        assert not deleted.extraction.files
        self.copy_python_scenario("supported/direct.py")
        recovered = ModwireApplication.create().generate_map_cached(
            "python", str(self.workspace), self.scan_policy(), cache
        )
        assert recovered == first
        assert self.owner(recovered, "ExampleProperties").inventory.properties.status is InventoryStatus.COMPLETE

    @pytest.mark.parametrize("language", ("python", "typescript", "java", "php", "ruby"))
    def test_authored_matrix_detects_property_changes_and_recovers(self, language: str) -> None:
        binding = self.binding(language)
        root = self.workspace / "example"
        shutil.copytree(self.contract.binding_root(binding), root)
        source = root / binding.fixture.sources[0].value
        mutation = self.repository / "tests/fixtures/computed_properties/mutations" / language / source.name
        shutil.copyfile(mutation, source)
        changed = self.application.generate_map(language, str(root), self.contract.binding_policy(binding))
        results = self.contract.evaluate_binding(self.application, LanguageId(language), changed, binding)
        assert any(not item.satisfied and "type evidence" in item.subject for item in results)
        shutil.copyfile(self.contract.binding_root(binding) / binding.fixture.sources[0].value, source)
        recovered = self.application.generate_map(language, str(root), self.contract.binding_policy(binding))
        results = self.contract.evaluate_binding(self.application, LanguageId(language), recovered, binding)
        assert results and all(item.satisfied for item in results)

    @pytest.mark.parametrize("scenario", ("direct", "alias", "qualified", "module_alias"))
    def test_cached_property_forms_keep_exact_owner_type_and_origin(
        self, scenario: str, python_scenarios: CodeMap
    ) -> None:
        source = python_scenarios.extraction.files[FileId(f"supported/{scenario}.py")]
        owner = next(item for item in source.declarations if item.name == "ExampleProperties")
        assert len(owner.properties) == 1
        property_ = owner.properties[0]
        assert property_.owner_declaration_id == owner.declaration_id
        assert property_.name == "example_value"
        assert property_.type.root.form.kind is SourceTypeKind.NAMED
        assert property_.type.root.form.name == "str"
        assert [item.kind for item in property_.origins] == [SourcePropertyOriginKind.ACCESSOR]
        assert owner.inventory.properties.status is InventoryStatus.COMPLETE
        relation = source.member_relations[0]
        assert relation.kind is SourceMemberRelationKind.GETTER_OF
        assert relation.target.kind is SourceBindingKind.RESOLVED
        assert relation.target.declaration_id == property_.declaration_id

    @pytest.mark.parametrize(
        "scenario",
        (
            "member_annotation_only",
            "member_unrelated",
            "member_parameter",
            "member_local_owner",
            "member_alias_cycle",
            "member_expanding_cycle",
            "member_nonlocal_parameter",
            "member_nonlocal_parameter_assignment",
            "member_nonlocal_with",
            "member_nonlocal_parameter_chain",
            "member_global_declaration_only",
        ),
    )
    def test_unrelated_member_statements_preserve_proven_cached_properties(
        self, scenario: str, python_scenarios: CodeMap
    ) -> None:
        source = python_scenarios.extraction.files[FileId(f"supported/{scenario}.py")]
        owner = next(item for item in source.declarations if item.name == "ExampleProperties")
        assert len(owner.properties) == 1
        property_ = owner.properties[0]
        assert property_.name == "example_value"
        assert property_.owner_declaration_id == owner.declaration_id
        assert property_.type.root.form.kind is SourceTypeKind.NAMED
        assert property_.type.root.form.name == "str"
        method = owner.methods[0]
        assert not any(
            limitation.location.kind is InventoryLocationKind.SOURCE
            and (limitation.location.start_line, limitation.location.end_line) == (method.line_start, method.line_end)
            for limitation in owner.inventory.properties.limitations
        )
        relations = source.member_relations
        assert len(relations) == 1
        assert relations[0].kind is SourceMemberRelationKind.GETTER_OF
        assert relations[0].source_declaration_id == method.declaration_id
        assert relations[0].target.kind is SourceBindingKind.RESOLVED
        assert relations[0].target.declaration_id == property_.declaration_id

    def test_recognized_method_decorators_do_not_create_properties_or_limitations(self) -> None:
        self.copy_python_scenario("ordinary.py")
        owner = self.owner(
            self.application.generate_map("python", str(self.workspace), self.scan_policy()), "ExampleOrdinary"
        )
        assert owner.properties == ()
        assert owner.inventory.properties.status is InventoryStatus.COMPLETE
        assert len((*owner.methods, *owner.abstract_methods)) == 4

    def test_aliased_abstract_property_retains_its_accessor_type_and_owner(self) -> None:
        self.copy_python_scenario("abstract_property.py")
        result = self.application.generate_map("python", str(self.workspace), self.scan_policy())
        owner = self.owner(result, "ExampleProperties")
        assert len(owner.properties) == len(owner.abstract_methods) == 1
        property_ = owner.properties[0]
        assert property_.owner_declaration_id == owner.declaration_id
        assert property_.type.root.form.kind is SourceTypeKind.NAMED
        assert property_.type.root.form.name == "str"
        assert owner.inventory.properties.status is InventoryStatus.COMPLETE
        relation = result.extraction.files[FileId("example.py")].member_relations[0]
        assert relation.kind is SourceMemberRelationKind.GETTER_OF
        assert relation.source_declaration_id == owner.abstract_methods[0].declaration_id

    @pytest.mark.parametrize("language", ("python", "typescript", "java", "php", "ruby"))
    def test_ordinary_and_empty_classes_remain_complete_without_invented_properties(self, language: str) -> None:
        code_map = self.example_map(language)
        for name in ("ExampleOrdinary", "ExampleEmpty"):
            owner = self.owner(code_map, name)
            assert owner.properties == ()
            assert owner.inventory.properties.status is InventoryStatus.COMPLETE
        assert [method.name for method in self.owner(code_map, "ExampleOrdinary").methods] == ["get_example"]

    @pytest.mark.parametrize("language", ("python", "typescript", "java", "php", "ruby"))
    def test_public_round_trip_and_reopened_cache_preserve_computed_property_evidence(self, language: str) -> None:
        root = self.repository / "tests/fixtures/code_map/computed_properties" / language
        cache = self.cache_options(f"example-computed-{language}")
        expected = self.example_map(language)
        cold = self.application.generate_map_cached_with_diagnostics(language, str(root), self.scan_policy(), cache)
        warm = ModwireApplication.create().generate_map_cached_with_diagnostics(
            language, str(root), self.scan_policy(), cache
        )
        assert cold.value == warm.value == expected
        assert cold.outcome(CacheStage.CODE_MAP).stored == 1
        assert warm.outcome(CacheStage.CODE_MAP).hits == 1
        assert warm.outcome(CacheStage.CODE_MAP).computed == 0
        assert CodeMap.model_validate_json(expected.to_json()) == expected

    @pytest.mark.parametrize("language", ("python", "typescript"))
    def test_getter_setter_origins_bind_to_one_exact_property(self, language: str) -> None:
        result = self.example_map(language)
        owner = self.owner(result, "ExampleProperties")
        property_ = next(item for item in owner.properties if item.name == "example_value")
        assert [origin.kind for origin in property_.origins] == [SourcePropertyOriginKind.ACCESSOR] * 2
        source = next(iter(result.extraction.files.values()))
        relations = [
            item
            for item in source.member_relations
            if item.kind is not SourceMemberRelationKind.PROPERTY_CANDIDATE
            and item.target.kind is SourceBindingKind.RESOLVED
            and item.target.declaration_id == property_.declaration_id
        ]
        assert {item.kind for item in relations} == {
            SourceMemberRelationKind.GETTER_OF,
            SourceMemberRelationKind.SETTER_OF,
        }
        assert len({item.source_declaration_id for item in relations}) == 2

    def test_php_hook_field_retains_explicit_method_binding_boundary(self) -> None:
        result = self.example_map("php")
        source = next(iter(result.extraction.files.values()))
        owner = self.owner(result, "ExampleProperties")
        assert {item.name for item in owner.properties} == {"example_value", "example_sibling"}
        assert not owner.methods
        assert source.inventory.member_relations.status is InventoryStatus.INCOMPLETE
        assert any("Property hook" in item.description for item in source.inventory.member_relations.limitations)

    @pytest.mark.parametrize("language", ("python", "typescript", "java", "php", "ruby"))
    def test_five_language_matrix_matches_independent_property_expectations(self, language: str) -> None:
        binding = self.binding(language)
        observed = self.example_map(language)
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
            ("accessor_properties", {"python", "typescript", "java", "ruby"}),
            ("cached_properties", {"python"}),
        ):
            applicability = expected.features[Identifier(feature)][LanguageId(language)]
            assert applicability.applicable == (language in supported)
            assert applicability.reason
            assert applicability.evidence == ((binding.scenario,) if language in supported else ())
