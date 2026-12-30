import pytest

from modwire.application import (
    SourceBindingKind,
    SourceFile,
    SourceParameterBindingKind,
    SourceParameterKind,
    SourceTypeKind,
)

from .base import StructuralPayloadCase


class TestVisibility(StructuralPayloadCase):
    def test_ruby_preserves_aliases_forwarding_and_member_origins(
        self, native_language: str, native_structure: SourceFile
    ) -> None:
        if native_language != "ruby":
            self.assert_owner(native_structure, native_language)
            return
        source = native_structure
        owner = next(item for item in source.declarations if item.name == "ExampleOwner")
        method = next(item for item in owner.methods if item.name == "example_method")
        (alias,) = source.callable_aliases
        assert alias.name == "example_alias" and alias.target_reference == "example_method"
        assert alias.owner.kind is SourceBindingKind.RESOLVED and alias.owner.declaration_id == owner.declaration_id
        assert alias.target.kind is SourceBindingKind.RESOLVED and alias.target.declaration_id == method.declaration_id
        assert all(item.declaration_id != alias.declaration_id for item in source.canonical_callables())
        assert tuple(item.kind.value for item in method.parameters) == (
            "positional_only",
            "positional_only",
            "variadic_positional",
            "named_only",
            "variadic_named",
            "block",
        )
        assert method.parameters[1].default.model_dump(mode="json") == {"kind": "authored", "expression": '""'}
        assert all(item.default.kind.value == "absent" for item in method.parameters[2:])
        forwarded = next(item for item in owner.methods if item.name == "example_forward").parameters
        assert len(forwarded) == 1 and forwarded[0].kind is SourceParameterKind.FORWARDING
        assert forwarded[0].binding.kind is SourceParameterBindingKind.ANONYMOUS
        assert forwarded[0].default.kind.value == "absent"
        property_ = next(item for item in owner.properties if item.name == "example_value")
        assert {origin.kind.value for origin in property_.origins} == {"attribute_declaration"}
        instance_variable = next(item for item in owner.properties if item.name == "@example_value")
        assert {origin.kind.value for origin in instance_variable.origins} == {"instance_write"}
        relations = tuple(
            item for item in source.declaration_relations if item.source_declaration_id == owner.declaration_id
        )
        assert {item.target_reference for item in relations} == {
            "ExampleBase",
            "ExampleIncluded",
            "ExamplePrepended",
            "ExampleExtended",
        }
        assert all(item.target_type.root.form.kind is SourceTypeKind.NAMED for item in relations)
        assert next(item for item in owner.methods if item.name == "initialize").visibility.value == "private"
        assert method.visibility.value == "public"

    @pytest.mark.parametrize("method_name", ("initialize", "initialize_copy", "initialize_clone", "initialize_dup"))
    def test_ruby_initializing_visibility_preserves_native_overrides(
        self, native_language: str, native_structure: SourceFile, method_name: str
    ) -> None:
        if native_language != "ruby":
            self.assert_owner(native_structure, native_language)
            assert not any(
                method.name == method_name for owner in native_structure.declarations for method in owner.methods
            )
            return
        root = self.workspace / "example-ruby-visibility"
        root.mkdir()
        (root / "example.rb").write_text(self.fixture_source(f"behavioral/ruby_initializing/{method_name}.rb"))
        source = self.application.generate_map("ruby", str(root), self.scan_policy()).extraction.files["example.rb"]
        observed = {
            declaration.name: (declaration.methods[0].visibility.value, declaration.methods[0].visibility_origin.value)
            for declaration in source.declarations
        }
        assert observed == {
            "ExampleDefault": ("private", "language_default"),
            "ExampleOverride": ("public", "explicit"),
            "ExampleSingleton": ("public", "language_default"),
            "ExampleSingletonScope": ("public", "language_default"),
        }
