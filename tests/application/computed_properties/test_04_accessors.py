import pytest

from modwire.application import (
    CodeMap,
    FileId,
    InventoryLocationKind,
    InventoryStatus,
    SourceBindingKind,
    SourceMemberRelationKind,
    SourcePropertyOriginKind,
    SourceTypeKind,
)

from .base import ComputedPropertyCase


class TestAccessors(ComputedPropertyCase):
    @pytest.mark.parametrize("scenario", ("direct", "alias", "qualified", "module_alias"))
    def test_cached_property_forms_keep_exact_owner_type_and_origin(
        self, native_properties: CodeMap, scenario: str, python_scenarios: CodeMap
    ) -> None:
        if native_properties.producer.extractor.language != "python":
            self.assert_native_accessors(native_properties)
            return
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
        self, native_properties: CodeMap, scenario: str, python_scenarios: CodeMap
    ) -> None:
        if native_properties.producer.extractor.language != "python":
            self.assert_native_accessors(native_properties)
            return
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

    def test_recognized_method_decorators_do_not_create_properties_or_limitations(
        self, native_properties: CodeMap
    ) -> None:
        if native_properties.producer.extractor.language != "python":
            self.assert_native_accessors(native_properties)
            return
        self.copy_python_scenario("ordinary.py")
        owner = self.owner(
            self.application.generate_map("python", str(self.workspace), self.scan_policy()), "ExampleOrdinary"
        )
        assert owner.properties == ()
        assert owner.inventory.properties.status is InventoryStatus.COMPLETE
        assert len((*owner.methods, *owner.abstract_methods)) == 4

    def test_aliased_abstract_property_retains_its_accessor_type_and_owner(self, native_properties: CodeMap) -> None:
        if native_properties.producer.extractor.language != "python":
            self.assert_native_accessors(native_properties)
            return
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
