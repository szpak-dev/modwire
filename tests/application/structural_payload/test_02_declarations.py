from modwire.application import (
    SourceBindingKind,
    SourceDeclarationPayloadKind,
    SourceFile,
    SourceParameterBindingKind,
    SourceParameterKind,
    SourceTypeKind,
)

from .base import StructuralPayloadCase


class TestDeclarations(StructuralPayloadCase):
    def test_python_preserves_authored_structural_payloads(
        self, native_language: str, native_structure: SourceFile
    ) -> None:
        if native_language != "python":
            self.assert_owner(native_structure, native_language)
            return
        source = native_structure
        declarations = {item.name: item for item in source.declarations}
        owner = declarations["ExampleOwner"]
        properties = {item.name: item for item in owner.properties}
        assert {origin.kind.value for origin in properties["example_value"].origins} == {"field", "instance_write"}
        assert tuple(origin.kind.value for origin in properties["example_property"].origins) == ("accessor", "accessor")
        assert {relation.kind.value for relation in source.member_relations} == {"getter_of", "setter_of"}
        assert all(
            relation.target.kind is SourceBindingKind.RESOLVED
            and relation.target.declaration_id == properties["example_property"].declaration_id
            for relation in source.member_relations
        )
        function = next(item for item in source.functions if item.name == "example_function")
        assert tuple(parameter.kind.value for parameter in function.parameters) == (
            "positional_only",
            "positional_only",
            "named_only",
        )
        assert tuple(parameter.default.model_dump(mode="json") for parameter in function.parameters) == (
            {"kind": "absent"},
            {"kind": "absent"},
            {"kind": "authored", "expression": '""'},
        )
        assert tuple(parameter.is_optional for parameter in function.parameters) == (False, False, True)
        typed = next(item for item in source.functions if item.name == "example_types")
        mixed, quoted, tuple_, callable_ = (parameter.type for parameter in typed.parameters)
        assert mixed.root.form.kind is SourceTypeKind.NAMED and mixed.root.form.name == "dict"
        assert mixed.root.children[1].form.kind is SourceTypeKind.NAMED
        assert mixed.root.children[1].form.name == "list"
        assert mixed.root.children[1].children[0].form.kind is SourceTypeKind.UNION
        assert quoted.root.form.kind is SourceTypeKind.NAMED and quoted.root.form.name == "ExampleOwner"
        assert tuple_.root.form.kind is SourceTypeKind.TUPLE and len(tuple_.root.children) == 2
        assert callable_.root.form.kind is SourceTypeKind.CALLABLE and len(callable_.root.children) == 2
        assert callable_.root.form.parameter_metadata[0].kind is SourceParameterKind.POSITIONAL_ONLY
        assert callable_.root.form.parameter_metadata[0].binding.kind is SourceParameterBindingKind.ANONYMOUS
        assert not any(item.limitations for item in (mixed, quoted, tuple_, callable_))
        alias = declarations["ExampleAlias"].payload
        assert alias.kind is SourceDeclarationPayloadKind.ALIAS
        assert alias.target.root.form.kind is SourceTypeKind.NAMED and alias.target.root.form.name == "dict"
        assert tuple(child.form.model_dump(mode="json") for child in alias.target.root.children) == (
            self.unresolved("str", "unobserved"),
            self.unresolved("int", "unobserved"),
        )
        parameter = declarations["ExampleGeneric"].type_parameters[0]
        assert parameter.name == "T" and parameter.bound_kind.value == "upper"
        assert parameter.bounds[0].root.form.model_dump(mode="json") == self.unresolved("str", "unobserved")
        assert owner.visibility_origin.value == "language_default"
        assert owner.visibility_convention.model_dump(mode="json") == {"kind": "naming", "value": "public"}
        assert all(export.binding.kind is SourceBindingKind.RESOLVED for export in source.exports)

    def test_typescript_preserves_signatures_overloads_and_bindings(
        self, native_language: str, native_structure: SourceFile
    ) -> None:
        if native_language != "typescript":
            self.assert_owner(native_structure, native_language)
            return
        source = native_structure
        declarations = {item.name: item for item in source.declarations}
        contract = declarations["ExampleContract"]
        assert tuple(signature.kind.value for signature in contract.signatures) == ("call", "construct", "index")
        assert tuple(len(signature.parameters) for signature in contract.signatures) == (2, 1, 1)
        assert tuple(signature.line_start for signature in contract.signatures) == (2, 3, 4)
        assert len({signature.declaration_id for signature in contract.signatures}) == 3
        optional = contract.signatures[0].parameters[1]
        assert optional.is_optional and optional.default.kind.value == "absent"
        owner = declarations["ExampleOwner"]
        properties = {item.name: item for item in owner.properties}
        promoted = properties["exampleValue"]
        assert tuple(origin.kind.value for origin in promoted.origins) == ("promoted_parameter",)
        assert tuple(modifier.value for modifier in promoted.modifiers) == ("readonly",)
        assert promoted.visibility_origin.value == "explicit"
        assert {origin.kind.value for origin in properties["exampleProperty"].origins} == {"accessor"}
        methods = tuple(item for item in owner.methods if item.name == "exampleMethod")
        assert tuple(item.role.value for item in methods) == ("declaration", "declaration", "body")
        assert all(item.overload.membership_kind.value == "group" for item in methods)
        assert len({item.overload for item in methods}) == 1
        parameters = next(item for item in source.functions if item.name == "exampleParameters").parameters
        assert tuple(item.is_optional for item in parameters) == (False, True, True, True)
        assert tuple(item.default.model_dump(mode="json") for item in parameters) == (
            {"kind": "absent"},
            {"kind": "authored", "expression": "''"},
            {"kind": "absent"},
            {"kind": "absent"},
        )
        mixed, tuple_, callback, pattern = next(
            item for item in source.functions if item.name == "exampleTypes"
        ).parameters
        assert mixed.type.root.form.model_dump(mode="json") == self.unresolved("Map", "unobserved")
        assert mixed.type.root.children[1].form.model_dump(mode="json") == self.unresolved("Array", "unobserved")
        assert mixed.type.root.children[1].children[0].form.kind is SourceTypeKind.UNION
        assert tuple_.type.root.form.kind is SourceTypeKind.TUPLE
        assert callback.type.root.form.kind is SourceTypeKind.CALLABLE
        assert pattern.binding.model_dump(mode="json") == {
            "kind": "pattern",
            "syntax": "{ exampleValue }",
            "bound_names": ["exampleValue"],
        }
        assert tuple(declarations[name].payload.kind.value for name in ("ExampleAlias", "ExampleOtherAlias")) == (
            "object_alias",
            "object_alias",
        )
        assert tuple(
            declarations[name].properties[0].type.root.form.model_dump(mode="json")
            for name in ("ExampleAlias", "ExampleOtherAlias")
        ) == (self.unresolved("string", "unobserved"), self.unresolved("number", "unobserved"))
        assert owner.type_parameters[0].name == "T"
        assert owner.type_parameters[0].bounds[0].root.form.model_dump(mode="json") == self.unresolved(
            "string", "unobserved"
        )
        assert {relation.kind.value for relation in source.member_relations} == {"getter_of", "setter_of"}
