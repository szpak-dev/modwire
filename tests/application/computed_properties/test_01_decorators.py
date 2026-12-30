import pytest

from modwire.application import (
    CodeMap,
    FileId,
    InventoryLocationKind,
    InventoryStatus,
    SourceMemberRelationKind,
)

from ...support.code_map_fixture.language_capability_matrix.oracle.scenario_kind import ScenarioKind
from ...support.code_map_fixture.language_capability_matrix.values.names.identifier import Identifier
from ...support.code_map_fixture.language_capability_matrix.values.names.language_id import LanguageId
from .base import ComputedPropertyCase


class TestDecorators(ComputedPropertyCase):
    @pytest.fixture(scope="module")
    def decorator_maps(self) -> dict[str, CodeMap]:
        return {name: self.example_map(name) for name in self.application.supported_languages() if name != "python"}

    def assert_decorator_boundary(self, observed: CodeMap) -> None:
        language = observed.language
        expected = self.contract.matrix.catalog.expected[self.binding(language).scenario].root
        assert expected.kind is ScenarioKind.SOURCE_FACTS
        boundary = expected.features[Identifier("cached_properties")][LanguageId(language)]
        assert not boundary.applicable and not boundary.evidence and boundary.reason
        (source,) = observed.extraction.files.values()
        assert all(item.kind is not SourceMemberRelationKind.PROPERTY_CANDIDATE for item in source.member_relations)
        assert not self.owner(observed, "ExampleOrdinary").properties
        assert self.owner(observed, "ExampleProperties").properties

    @pytest.mark.parametrize(
        ("language", "scenario"),
        (
            ("python", "unknown"),
            ("python", "wrapped_outer"),
            ("python", "wrapped_inner"),
            ("python", "called_cached"),
            ("python", "called_property"),
            ("python", "unbound_setter"),
            ("python", "unbound_getter"),
            ("python", "static_outer"),
            ("python", "static_inner"),
            ("python", "global_shadow"),
            ("python", "class_shadow"),
            ("python", "module_shadow"),
            ("python", "builtin_shadow"),
            ("typescript", "native_accessors"),
            ("java", "annotation_member"),
            ("ruby", "attr_declaration"),
            ("php", "property_hook"),
        ),
    )
    def test_unknown_shadowed_and_wrapped_decorators_keep_local_uncertainty(
        self, language: str, scenario: str, python_scenarios: CodeMap, decorator_maps: dict[str, CodeMap]
    ) -> None:
        if language != "python":
            observed = decorator_maps[language]
            self.assert_decorator_boundary(observed)
            (source,) = observed.extraction.files.values()
            ordinary = self.owner(observed, "ExampleOrdinary")
            assert [method.name for method in ordinary.methods] == ["get_example"]
            assert ordinary.inventory.properties.status is InventoryStatus.COMPLETE
            assert not ordinary.inventory.properties.limitations
            return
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
        ("language", "scenario"),
        (
            ("python", "member_assigned"),
            ("python", "member_deleted"),
            ("python", "member_module_alias"),
            ("python", "member_direct_alias"),
            ("python", "member_annotated"),
            ("python", "member_augmented"),
            ("python", "member_destructured"),
            ("python", "member_starred"),
            ("python", "member_loop"),
            ("python", "member_with"),
            ("python", "member_list_comprehension"),
            ("python", "member_set_comprehension"),
            ("python", "member_dict_comprehension"),
            ("python", "member_generator"),
            ("python", "member_alias_rebound"),
            ("python", "member_alias_reimported"),
            ("python", "member_alias_assignment"),
            ("python", "member_alias_chain"),
            ("python", "member_global"),
            ("python", "member_named_alias"),
            ("python", "member_unpacked_alias"),
            ("python", "member_long_alias_chain"),
            ("python", "member_nonlocal"),
            ("python", "member_global_alias"),
            ("python", "member_global_import"),
            ("python", "member_loop_alias"),
            ("python", "member_conditional_alias"),
            ("python", "member_boolean_alias"),
            ("python", "member_global_rebinding"),
            ("python", "member_global_reimport"),
            ("python", "member_pattern_capture"),
            ("python", "member_starred_rhs"),
            ("python", "member_comprehension_output"),
            ("python", "member_global_delete"),
            ("python", "member_global_declaration"),
            ("python", "member_mapping_capture"),
            ("python", "member_subscript_alias"),
            ("python", "member_subscript_receiver"),
            ("python", "member_conditional_receiver"),
            ("python", "member_nonlocal_chain"),
            ("python", "member_nonlocal_global_middle"),
            ("python", "member_target_named_alias"),
            ("python", "member_annotated_target_alias"),
            ("typescript", "native_accessors"),
            ("java", "annotation_member"),
            ("ruby", "attr_declaration"),
            ("php", "property_hook"),
        ),
    )
    def test_mutated_library_members_keep_method_local_uncertainty(
        self, language: str, scenario: str, python_scenarios: CodeMap, decorator_maps: dict[str, CodeMap]
    ) -> None:
        if language != "python":
            observed = decorator_maps[language]
            self.assert_decorator_boundary(observed)
            (source,) = observed.extraction.files.values()
            owner = self.owner(observed, "ExampleProperties")
            assert owner.inventory.properties.status is InventoryStatus.COMPLETE
            assert source.inventory.member_relations.status is (
                InventoryStatus.INCOMPLETE if scenario == "property_hook" else InventoryStatus.COMPLETE
            )
            assert {item.source_declaration_id for item in source.member_relations} == {
                method.declaration_id for method in owner.methods
            }
            assert all(
                item.target.declaration_id in {prop.declaration_id for prop in owner.properties}
                for item in source.member_relations
            )
            return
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

    @pytest.mark.parametrize(
        ("language", "scenario"),
        (
            ("python", "property_getter"),
            ("python", "property_setter"),
            ("python", "property_deleter"),
            ("python", "cached_property_getter"),
            ("python", "cached_property_setter"),
            ("python", "cached_property_deleter"),
            ("typescript", "native_accessors"),
            ("java", "annotation_member"),
            ("ruby", "attr_declaration"),
            ("php", "property_hook"),
        ),
    )
    def test_rebound_or_cached_properties_do_not_grant_accessor_bindings(
        self, language: str, scenario: str, python_scenarios: CodeMap, decorator_maps: dict[str, CodeMap]
    ) -> None:
        if language != "python":
            observed = decorator_maps[language]
            self.assert_decorator_boundary(observed)
            (source,) = observed.extraction.files.values()
            self.assert_native_accessors(observed)
            assert len(source.member_relations) == (2 if scenario == "native_accessors" else 0)
            return
        source = python_scenarios.extraction.files[FileId(f"bindings/{scenario}.py")]
        owner = source.declarations[0]
        assert owner.inventory.properties.status is InventoryStatus.INCOMPLETE
        assert source.member_relations[-1].kind is SourceMemberRelationKind.PROPERTY_CANDIDATE
        assert source.member_relations[-1].owner_declaration_id == owner.declaration_id
        assert all(relation.kind is not SourceMemberRelationKind.SETTER_OF for relation in source.member_relations)
