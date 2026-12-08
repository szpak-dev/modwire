from dataclasses import replace

import pytest
from pydantic import ValidationError

from modwire.application import (
    CodeMap,
    CodeValidationError,
    CodeViolation,
    SourceClassProperty,
    SourceOrdinaryPropertyPayload,
    SourcePropertyPayloadKind,
    SourceTupleElementMode,
    SourceTypeKind,
    SourceTypeObservation,
    SourceTypeSyntaxKind,
)

from .base_test import ApplicationTestCase


class TestTupleEnumBoundaries(ApplicationTestCase):
    def example_map(self, language: str) -> CodeMap:
        return self.application.generate_map(
            language, self.repository / "tests/fixtures/tuple_enum" / language, self.scan_policy()
        )

    def example_properties(self, code_map: CodeMap, owner: str) -> tuple[SourceClassProperty, ...]:
        return next(
            declaration.properties
            for source in code_map.extraction.files.values()
            for declaration in source.declarations
            if declaration.declaration_id.qualified_name.split(".")[-1] == owner
        )

    @pytest.mark.parametrize(
        "form",
        (
            {"kind": "tuple"},
            {"kind": "tuple", "element_mode": "example_unknown"},
            {"kind": "tuple", "element_mode": None},
            {"kind": "tuple", "element_mode": True},
            {"kind": "tuple", "element_mode": "fixed", "example_extra": 1},
        ),
    )
    def test_public_type_document_rejects_missing_or_invalid_tuple_mode(self, form: dict[str, object]) -> None:
        with pytest.raises(ValidationError):
            SourceTypeObservation.model_validate({"root": {"form": form, "children": []}, "limitations": []})

    @pytest.mark.parametrize("count", (0, 2, 3))
    def test_public_type_document_rejects_repeated_tuple_without_exactly_one_child(self, count: int) -> None:
        with pytest.raises(CodeValidationError) as raised:
            SourceTypeObservation.model_validate(
                {
                    "root": {
                        "form": {"kind": "tuple", "element_mode": "repeated"},
                        "children": [{"form": {"kind": "named", "name": "Example"}, "children": []}] * count,
                    },
                    "limitations": [],
                }
            )
        assert raised.value.violation is CodeViolation.INVALID_TYPE_ARITY

    @pytest.mark.parametrize("language", ("python", "typescript", "php", "java"))
    def test_ordinary_fields_do_not_acquire_enum_payloads(self, language: str) -> None:
        properties = self.example_properties(self.example_map(language), "ExampleOrdinary")
        assert {item.name for item in properties} == {"EXAMPLE_INT", "EXAMPLE_STRING"}
        assert all(item.payload.kind is SourcePropertyPayloadKind.ORDINARY for item in properties)
        assert all(origin.kind.value != "enum_member" for item in properties for origin in item.origins)

    def test_ruby_enum_named_superclass_and_constants_do_not_invent_enum_membership(self) -> None:
        source = self.example_map("ruby").extraction.files["example.rb"]
        assert {item.name for item in source.values} == {
            "ExampleValues.EXAMPLE_INT",
            "ExampleValues.EXAMPLE_STRING",
            "ExampleOrdinary.EXAMPLE_INT",
            "ExampleOrdinary.EXAMPLE_STRING",
        }
        properties = self.example_properties(self.example_map("ruby"), "ExampleValues")
        assert {item.name for item in properties} == {"@example_int", "@example_string"}
        assert all(item.payload.kind is SourcePropertyPayloadKind.ORDINARY for item in properties)
        assert all(origin.kind.value != "enum_member" for item in properties for origin in item.origins)

    def test_shadowed_python_enum_is_ordinary_even_after_scanning_real_enums(self) -> None:
        first = self.example_map("python")
        shadow = first.extraction.files["example_shadow.py"]
        properties = next(item.properties for item in shadow.declarations if item.name == "ExampleValues")
        assert {item.name for item in properties} == {"EXAMPLE_INT", "EXAMPLE_STRING"}
        assert all(item.payload.kind is SourcePropertyPayloadKind.ORDINARY for item in properties)
        assert self.example_map("python") == first

    def test_python_ignored_private_descriptor_and_annotation_members_are_not_enums(self) -> None:
        properties = self.example_properties(self.example_map("python"), "ExampleValues")
        members = {item.name for item in properties if item.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER}
        assert members == {"EXAMPLE_INT", "EXAMPLE_STRING", "EXAMPLE_BOOL", "EXAMPLE_AUTO", "EXAMPLE_FORCED"}

    @pytest.mark.parametrize(
        "language, owner",
        (
            ("python", "ExampleValues"),
            ("typescript", "ExampleValues"),
            ("php", "ExampleStrings"),
            ("java", "ExampleValues"),
        ),
    )
    def test_public_enum_property_rejects_ordinary_payload(self, language: str, owner: str) -> None:
        member = next(
            item
            for item in self.example_properties(self.example_map(language), owner)
            if item.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
        )
        with pytest.raises(CodeValidationError) as raised:
            replace(member, payload=SourceOrdinaryPropertyPayload(kind=SourcePropertyPayloadKind.ORDINARY))
        assert raised.value.violation is CodeViolation.INVALID_PROPERTY_PAYLOAD

    @pytest.mark.parametrize(
        "language, owner",
        (
            ("python", "ExampleValues"),
            ("typescript", "ExampleValues"),
            ("php", "ExampleStrings"),
            ("java", "ExampleValues"),
        ),
    )
    def test_public_ordinary_property_rejects_an_enum_payload(self, language: str, owner: str) -> None:
        code_map = self.example_map(language)
        member = next(
            item
            for item in self.example_properties(code_map, owner)
            if item.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
        )
        ordinary = self.example_properties(code_map, "ExampleOrdinary")[0]
        with pytest.raises(CodeValidationError) as raised:
            replace(ordinary, payload=member.payload)
        assert raised.value.violation is CodeViolation.INVALID_PROPERTY_PAYLOAD

    @pytest.mark.parametrize("language", ("python", "typescript", "php", "java", "ruby"))
    def test_public_map_rejects_legacy_properties_without_required_payload(self, language: str) -> None:
        original = self.example_map(language)
        serialized = original.model_dump_json()
        marker = '"payload":{"kind":"ordinary"},'
        assert marker in serialized
        with pytest.raises(ValidationError) as raised:
            CodeMap.model_validate_json(serialized.replace(marker, "", 1))
        assert any(error["loc"][-1] == "payload" for error in raised.value.errors())
        assert CodeMap.model_validate_json(serialized) == original

    def test_python_enum_classification_follows_source_edits_and_recovers(self) -> None:
        path = self.workspace / "example.py"
        original_source = self.fixture_source("tuple_enum/python/example.py")
        path.write_text(original_source, encoding="utf-8")
        first = self.application.generate_map("python", self.workspace, self.scan_policy())
        original = self.example_properties(first, "ExampleValues")
        assert any(item.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER for item in original)
        path.write_text(self.fixture_source("tuple_enum/python/example_shadow.py"), encoding="utf-8")
        changed = self.application.generate_map("python", self.workspace, self.scan_policy())
        properties = self.example_properties(changed, "ExampleValues")
        assert {item.name for item in properties} == {"EXAMPLE_INT", "EXAMPLE_STRING"}
        assert all(item.payload.kind is SourcePropertyPayloadKind.ORDINARY for item in properties)
        path.write_text(original_source, encoding="utf-8")
        assert self.application.generate_map("python", self.workspace, self.scan_policy()) == first

    @pytest.mark.parametrize("language", ("python", "typescript"))
    def test_empty_fixed_repeated_and_nested_tuples_keep_distinct_modes(self, language: str) -> None:
        code_map = self.example_map(language)
        parameters = (
            code_map.extraction.files["example.py" if language == "python" else "example.ts"].functions[0].parameters
        )
        empty, fixed, repeated, nested = (item.type.root for item in parameters[:4])
        for node, mode, count in (
            (empty, SourceTupleElementMode.FIXED, 0),
            (fixed, SourceTupleElementMode.FIXED, 2),
            (repeated, SourceTupleElementMode.REPEATED, 1),
            (nested, SourceTupleElementMode.FIXED, 2),
            (nested.children[0], SourceTupleElementMode.REPEATED, 1),
            (nested.children[1], SourceTupleElementMode.FIXED, 2),
        ):
            assert node.form.kind is SourceTypeKind.TUPLE
            assert node.form.element_mode is mode
            assert len(node.children) == count
        assert fixed.children[0] == repeated.children[0]

    def test_python_repeated_tuple_keeps_alias_and_unsupported_child_evidence(self) -> None:
        parameters = self.example_map("python").extraction.files["example.py"].functions[0].parameters
        alias, unsupported = (item.type for item in parameters[-2:])
        assert alias.root.form.kind is SourceTypeKind.TUPLE
        assert alias.root.form.element_mode is SourceTupleElementMode.REPEATED
        assert alias.root.children[0].form.kind is SourceTypeKind.NAMED
        assert alias.root.children[0].form.name == "str"
        assert unsupported.root.form.kind is SourceTypeKind.TUPLE
        assert unsupported.root.form.element_mode is SourceTupleElementMode.REPEATED
        assert unsupported.root.children[0].form.kind is SourceTypeKind.NAMED
        assert unsupported.root.children[0].form.name == "Literal"
        assert unsupported.root.children[0].children[0].form.kind is SourceTypeKind.UNSUPPORTED
        assert tuple(item.node_path for item in unsupported.limitations) == ((0, 0),)
        assert unsupported.limitations[0].syntax.kind is SourceTypeSyntaxKind.OBSERVED
        assert unsupported.limitations[0].syntax.expression == "'example'"

    def test_typescript_arrays_remain_distinct_from_repeated_tuples(self) -> None:
        parameters = self.example_map("typescript").extraction.files["example.ts"].functions[0].parameters
        assert parameters[-1].type.root.form.kind is SourceTypeKind.ARRAY
        assert parameters[2].type.root.form.kind is SourceTypeKind.TUPLE
        assert parameters[-1].type.root.children == parameters[2].type.root.children

    @pytest.mark.parametrize(
        "language, owner, expected",
        (
            ("python", "ExampleValues", {"EXAMPLE_INT": "int", "EXAMPLE_STRING": "str", "EXAMPLE_BOOL": "bool"}),
            ("python", "ExampleIntegers", {"EXAMPLE_VALUE": "int"}),
            ("python", "ExampleStrings", {"EXAMPLE_VALUE": "str"}),
            ("python", "ExampleFlags", {"EXAMPLE_VALUE": "int"}),
            ("python", "ExampleIntegerFlags", {"EXAMPLE_VALUE": "int"}),
            ("typescript", "ExampleValues", {"EXAMPLE_INT": "number", "EXAMPLE_STRING": "string"}),
            ("typescript", "ExampleAutomatic", {"EXAMPLE_FIRST": "number", "EXAMPLE_SECOND": "number"}),
            ("php", "ExampleStrings", {"EXAMPLE_VALUE": "string"}),
            ("php", "ExampleIntegers", {"EXAMPLE_VALUE": "int"}),
        ),
    )
    def test_enum_members_keep_nominal_owner_separate_from_backing_types(
        self, language: str, owner: str, expected: dict[str, str]
    ) -> None:
        properties = {item.name: item for item in self.example_properties(self.example_map(language), owner)}
        for name, backing in expected.items():
            member = properties[name]
            assert member.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
            assert member.type.root.form.kind is SourceTypeKind.NAMED
            assert member.type.root.form.name.split(".")[-1] == owner
            assert member.owner_declaration_id.qualified_name.split(".")[-1] == owner
            assert member.payload.backing_type.root.form.kind is SourceTypeKind.NAMED
            assert member.payload.backing_type.root.form.name == backing
            assert not member.payload.backing_type.limitations
            assert {origin.kind.value for origin in member.origins} == {"enum_member"}

    @pytest.mark.parametrize("language, owner", (("php", "ExampleUnits"), ("java", "ExampleValues")))
    def test_unit_enum_members_have_explicit_absent_backing(self, language: str, owner: str) -> None:
        members = tuple(
            item
            for item in self.example_properties(self.example_map(language), owner)
            if item.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
        )
        assert members
        for member in members:
            assert member.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
            assert member.payload.backing_type.root.form.kind is SourceTypeKind.ABSENT
            assert not member.payload.backing_type.limitations

    def test_python_dynamic_enum_backing_has_explicit_limitations(self) -> None:
        properties = {item.name: item for item in self.example_properties(self.example_map("python"), "ExampleValues")}
        for name in ("EXAMPLE_AUTO", "EXAMPLE_FORCED"):
            member = properties[name]
            assert member.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
            assert member.payload.backing_type.root.form.kind is SourceTypeKind.UNSUPPORTED
            assert tuple(item.node_path for item in member.payload.backing_type.limitations) == ((),)

    @pytest.mark.parametrize("language", ("python", "typescript", "php", "java", "ruby"))
    def test_map_round_trip_and_repeated_scan_preserve_all_tuple_and_enum_evidence(self, language: str) -> None:
        original = self.example_map(language)
        assert CodeMap.model_validate_json(original.to_json()) == original
        assert self.example_map(language) == original
