from modwire.application import (
    SourceBindingKind,
    SourceFile,
    SourceParameterKind,
    SourceTypeKind,
)

from .base import StructuralPayloadCase


class TestMembers(StructuralPayloadCase):
    def test_php_preserves_promoted_properties_reference_parameters_and_type_compositions(
        self, native_language: str, native_structure: SourceFile
    ) -> None:
        if native_language != "php":
            self.assert_owner(native_structure, native_language)
            return
        source = native_structure
        owner = next(
            item for item in source.declarations if item.declaration_id.qualified_name == "Example.ExampleOwner"
        )
        promoted = next(item for item in owner.properties if item.name == "exampleValue")
        assert tuple(origin.kind.value for origin in promoted.origins) == ("promoted_parameter",)
        assert tuple(modifier.value for modifier in promoted.modifiers) == ("readonly",)
        assert promoted.type.root.form.kind is SourceTypeKind.NULLABLE
        assert tuple(item.expression for item in promoted.assigned_values) == ("null",)
        parameters = next(item for item in owner.methods if item.name == "exampleMethod").parameters
        assert tuple(item.is_by_reference for item in parameters) == (True, False, False)
        assert tuple(item.default.model_dump(mode="json") for item in parameters) == (
            {"kind": "absent"},
            {"kind": "authored", "expression": "''"},
            {"kind": "absent"},
        )
        assert parameters[2].kind is SourceParameterKind.VARIADIC_POSITIONAL and parameters[2].is_optional
        typed = next(item for item in owner.methods if item.name == "exampleTypes")
        assert tuple(item.type.root.form.kind.value for item in typed.parameters) == ("intersection", "union")
        assert typed.return_type.root.form.kind is SourceTypeKind.NULLABLE
        relations = tuple(
            item for item in source.declaration_relations if item.source_declaration_id == owner.declaration_id
        )
        assert {item.target_reference for item in relations} == {"ExampleBase", "ExampleContract", "ExampleTrait"}
        assert all(item.target_type.root.form.kind is SourceTypeKind.NAMED for item in relations)
        assert all(item.target.kind is SourceBindingKind.RESOLVED for item in relations)
        assert all(item.visibility_origin.value == "explicit" for item in owner.methods)
        assert tuple(modifier.value for modifier in owner.modifiers) == ("final",)

    def test_java_preserves_wildcards_arrays_generics_and_authored_record_components(
        self, native_language: str, native_structure: SourceFile
    ) -> None:
        if native_language != "java":
            self.assert_owner(native_structure, native_language)
            return
        source = native_structure
        owner = next(
            item for item in source.declarations if item.declaration_id.qualified_name == "example.ExampleOwner"
        )
        assert tuple(modifier.value for modifier in owner.modifiers) == ("final",)
        property_ = next(item for item in owner.properties if item.name == "exampleValue")
        assert tuple(modifier.value for modifier in property_.modifiers) == ("final",)
        assert property_.visibility.value == "private" and property_.visibility_origin.value == "explicit"
        methods = tuple(item for item in owner.methods if item.name == "exampleMethod")
        assert tuple(item.role.value for item in methods) == ("body", "body")
        assert all(item.overload.membership_kind.value == "group" for item in methods)
        assert len({item.overload for item in methods}) == 1
        typed = next(item for item in owner.methods if item.name == "exampleTypes")
        wildcard = typed.parameters[1].type.root.children[1].children[0]
        assert wildcard.form.kind is SourceTypeKind.WILDCARD and wildcard.form.bound_kind.value == "upper"
        assert wildcard.children[0].form.model_dump(mode="json") == self.unresolved("Number", "external")
        assert typed.parameters[2].type.root.form.kind is SourceTypeKind.ARRAY
        assert typed.return_type == typed.parameters[1].type
        assert owner.type_parameters[0].name == "T"
        assert owner.type_parameters[0].bounds[0].root.form.model_dump(mode="json") == self.unresolved(
            "Number", "external"
        )
        record = next(
            item for item in source.declarations if item.declaration_id.qualified_name == "example.ExampleRecord"
        )
        assert tuple(item.name for item in record.properties) == ("exampleName", "exampleCount")
        assert all(
            tuple(origin.kind.value for origin in item.origins) == ("record_component",) for item in record.properties
        )
        assert not record.methods
        relations = tuple(
            item for item in source.declaration_relations if item.source_declaration_id == owner.declaration_id
        )
        assert {item.target_reference for item in relations} == {"ExampleBase", "ExampleContract"}
        assert all(item.target_type.root.form.kind is SourceTypeKind.NAMED for item in relations)
