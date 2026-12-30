import pytest

from modwire.application import (
    CodeMap,
    FileId,
    InventoryLocationKind,
    InventoryStatus,
    SourceMemberRelationKind,
)

from .base import ComputedPropertyCase


class TestDecorators(ComputedPropertyCase):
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
        self, native_properties: CodeMap, scenario: str, python_scenarios: CodeMap
    ) -> None:
        if native_properties.producer.extractor.language != "python":
            self.assert_native_accessors(native_properties)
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
        self, native_properties: CodeMap, scenario: str, python_scenarios: CodeMap
    ) -> None:
        if native_properties.producer.extractor.language != "python":
            self.assert_native_accessors(native_properties)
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

    @pytest.mark.parametrize("accessor", ("getter", "setter", "deleter"))
    @pytest.mark.parametrize("initial", ("cached_property", "property"))
    def test_rebound_or_cached_properties_do_not_grant_accessor_bindings(
        self, native_properties: CodeMap, initial: str, accessor: str, python_scenarios: CodeMap
    ) -> None:
        if native_properties.producer.extractor.language != "python":
            self.assert_native_accessors(native_properties)
            return
        source = python_scenarios.extraction.files[FileId(f"bindings/{initial}_{accessor}.py")]
        owner = source.declarations[0]
        assert owner.inventory.properties.status is InventoryStatus.INCOMPLETE
        assert source.member_relations[-1].kind is SourceMemberRelationKind.PROPERTY_CANDIDATE
        assert source.member_relations[-1].owner_declaration_id == owner.declaration_id
        assert all(relation.kind is not SourceMemberRelationKind.SETTER_OF for relation in source.member_relations)
