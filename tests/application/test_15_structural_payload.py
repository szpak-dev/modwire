import json

import pytest
from pydantic import ValidationError

from modwire.application import (
    CodeMap,
    CodeValidationError,
    CodeViolation,
    SourceBindingKind,
    SourceDeclarationPayloadKind,
    SourceFile,
    SourceParameterBindingKind,
    SourceParameterKind,
    SourceTypeKind,
    SourceTypeNode,
    SourceTypeObservation,
)

from .base_test import ApplicationTestCase


class TestStructuralPayload(ApplicationTestCase):
    def structural_source(self, language: str, relative_path: str) -> SourceFile:
        root = self.repository / "tests/fixtures/structural_fidelity"
        code_map = self.application.generate_map(language, str(root), self.scan_policy())
        return code_map.extraction.files[relative_path]

    def test_python_preserves_authored_structural_payloads(self) -> None:
        source = self.structural_source("python", "python/src/example.py")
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
            {"kind": "named", "name": "str"},
            {"kind": "named", "name": "int"},
        )
        parameter = declarations["ExampleGeneric"].type_parameters[0]
        assert parameter.name == "T" and parameter.bound_kind.value == "upper"
        assert parameter.bounds[0].root.form.model_dump(mode="json") == {"kind": "named", "name": "str"}
        assert owner.visibility_origin.value == "language_default"
        assert owner.visibility_convention.model_dump(mode="json") == {"kind": "naming", "value": "public"}
        assert all(export.binding.kind is SourceBindingKind.RESOLVED for export in source.exports)

    def test_typescript_preserves_signatures_overloads_and_bindings(self) -> None:
        source = self.structural_source("typescript", "typescript/src/example.ts")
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
        assert mixed.type.root.form.model_dump(mode="json") == {"kind": "named", "name": "Map"}
        assert mixed.type.root.children[1].form.model_dump(mode="json") == {"kind": "named", "name": "Array"}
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
        ) == ({"kind": "named", "name": "string"}, {"kind": "named", "name": "number"})
        assert owner.type_parameters[0].name == "T"
        assert owner.type_parameters[0].bounds[0].root.form.model_dump(mode="json") == {
            "kind": "named",
            "name": "string",
        }
        assert {relation.kind.value for relation in source.member_relations} == {"getter_of", "setter_of"}

    def test_php_preserves_promoted_properties_reference_parameters_and_type_compositions(self) -> None:
        source = self.structural_source("php", "php/src/Example.php")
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

    def test_java_preserves_wildcards_arrays_generics_and_authored_record_components(self) -> None:
        source = self.structural_source("java", "java/src/Example.java")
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
        assert wildcard.children[0].form.model_dump(mode="json") == {"kind": "named", "name": "Number"}
        assert typed.parameters[2].type.root.form.kind is SourceTypeKind.ARRAY
        assert typed.return_type == typed.parameters[1].type
        assert owner.type_parameters[0].name == "T"
        assert owner.type_parameters[0].bounds[0].root.form.model_dump(mode="json") == {
            "kind": "named",
            "name": "Number",
        }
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

    def test_ruby_preserves_aliases_forwarding_and_member_origins(self) -> None:
        source = self.structural_source("ruby", "ruby/src/example.rb")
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
    def test_ruby_initializing_visibility_preserves_native_overrides(self, method_name: str) -> None:
        root = self.workspace / "example-ruby-visibility"
        root.mkdir()
        (root / "example.rb").write_text(
            f"class ExampleDefault\n  public\n  def {method_name}; end\nend\n"
            f"class ExampleOverride\n  def {method_name}; end\n  public :{method_name}\nend\n"
            f"class ExampleSingleton\n  def self.{method_name}; end\nend\n"
            f"class ExampleSingletonScope\n  class << self\n    def {method_name}; end\n  end\nend\n"
        )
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

    @pytest.mark.parametrize(
        "node",
        (
            {"form": {"kind": "array"}, "children": []},
            {"form": {"kind": "union"}, "children": []},
            {"form": {"kind": "nullable"}, "children": []},
            {"form": {"kind": "unsupported"}, "children": []},
        ),
    )
    def test_invalid_type_tree_rejects_without_poisoning_following_valid_observation(
        self, node: dict[str, object]
    ) -> None:
        with pytest.raises((CodeValidationError, ValidationError)):
            SourceTypeObservation.model_validate({"root": node, "limitations": []})
        valid = {"root": {"form": {"kind": "named", "name": "ExampleType"}, "children": []}, "limitations": []}
        assert SourceTypeObservation.model_validate(valid).model_dump(mode="json") == valid

    @pytest.mark.parametrize("deep", (False, True))
    def test_copied_type_trees_recheck_required_evidence(self, deep: bool) -> None:
        named = SourceTypeNode.model_validate({"form": {"kind": "named", "name": "Example"}, "children": []})
        unsupported = SourceTypeNode.model_validate({"form": {"kind": "unsupported"}, "children": []})
        original = SourceTypeNode.model_validate({"form": {"kind": "array"}, "children": [named]})
        assert SourceTypeObservation(root=original, limitations=()).limitations == ()

        changed = original.model_copy(update={"children": (unsupported,)}, deep=deep)

        with pytest.raises(CodeValidationError) as missing:
            SourceTypeObservation(root=changed, limitations=())
        assert missing.value.violation is CodeViolation.MISSING_TYPE_LIMITATION
        assert SourceTypeObservation(root=original, limitations=()).limitations == ()
        restored = changed.model_copy(update={"children": (named,)}, deep=deep)
        assert SourceTypeObservation(root=restored, limitations=()).limitations == ()

    def test_reused_type_tree_keeps_each_occurrences_limitation_evidence(self) -> None:
        observed = SourceTypeObservation.model_validate(
            {
                "root": {"form": {"kind": "unsupported"}, "children": []},
                "limitations": [
                    {
                        "node_path": [],
                        "reason": "unsupported_syntax",
                        "location": {"kind": "source", "start_line": 1, "end_line": 1},
                        "syntax": {"kind": "observed", "expression": "example()"},
                    }
                ],
            }
        )
        with pytest.raises(CodeValidationError) as missing:
            SourceTypeObservation(root=observed.root, limitations=())
        assert missing.value.violation is CodeViolation.MISSING_TYPE_LIMITATION
        misplaced = observed.limitations[0].model_copy(update={"node_path": (0,)})
        with pytest.raises(CodeValidationError) as invalid:
            SourceTypeObservation(root=observed.root, limitations=(misplaced,))
        assert invalid.value.violation is CodeViolation.INVALID_TYPE_LIMITATION
        assert SourceTypeObservation(root=observed.root, limitations=observed.limitations) == observed

    @pytest.mark.parametrize("language", ("python", "typescript", "php", "java", "ruby"))
    def test_native_structural_payload_survives_public_map_and_manifest_round_trips(self, language: str) -> None:
        root = self.repository / "tests/fixtures/structural_fidelity"
        code_map = self.application.generate_map(language, str(root), self.scan_policy())
        assert code_map.extraction.files_found > 0
        assert CodeMap.model_validate_json(code_map.to_json()) == code_map
        format_ = self.application.implementation_manifest_formats()[0]
        document = self.application.implementation_manifest(code_map, format_)
        manifest = self.application.read_implementation_manifest(document)
        assert manifest.schema_version == 12
        assert len(manifest.callables) == sum(
            len(source.canonical_callables()) for source in code_map.extraction.files.values()
        )
        assert json.loads(document.payload) == manifest.model_dump(mode="json")
