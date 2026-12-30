import pytest

from modwire.application import (
    InventoryStatus,
    SourceBindingKind,
    SourceMemberRelationKind,
    SourcePropertyOriginKind,
)

from ...support.code_map_fixture.language_capability_matrix.oracle.scenario_kind import ScenarioKind
from ...support.code_map_fixture.language_capability_matrix.values.names.identifier import Identifier
from ...support.code_map_fixture.language_capability_matrix.values.names.language_id import LanguageId
from .base import ComputedPropertyCase


class TestMatrix(ComputedPropertyCase):
    @pytest.mark.parametrize("language", ("python", "typescript", "java", "php", "ruby"))
    def test_ordinary_and_empty_classes_remain_complete_without_invented_properties(self, language: str) -> None:
        code_map = self.example_map(language)
        for name in ("ExampleOrdinary", "ExampleEmpty"):
            owner = self.owner(code_map, name)
            assert owner.properties == ()
            assert owner.inventory.properties.status is InventoryStatus.COMPLETE
        assert [method.name for method in self.owner(code_map, "ExampleOrdinary").methods] == ["get_example"]

    def test_accessor_relations_only_name_authored_methods(self, native_language: str) -> None:
        language = native_language
        result = self.example_map(language)
        owner = self.owner(result, "ExampleProperties")
        property_ = next(item for item in owner.properties if item.name == "example_value")
        source = next(iter(result.extraction.files.values()))
        if language in ("java", "php", "ruby"):
            assert source.member_relations == ()
            assert all(item.name != "example_value" for item in owner.methods)
            expected = InventoryStatus.INCOMPLETE if language == "php" else InventoryStatus.COMPLETE
            assert source.inventory.member_relations.status is expected
            return
        assert [origin.kind for origin in property_.origins] == [SourcePropertyOriginKind.ACCESSOR] * 2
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

    def test_php_hook_field_retains_explicit_method_binding_boundary(self, native_language: str) -> None:
        if native_language != "php":
            result = self.example_map(native_language)
            (source,) = result.extraction.files.values()
            assert self.owner(result, "ExampleProperties").properties
            assert source.inventory.member_relations.status is InventoryStatus.COMPLETE
            assert not source.inventory.member_relations.limitations
            return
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
