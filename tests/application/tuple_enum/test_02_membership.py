from dataclasses import replace

import pytest
from pydantic import ValidationError

from modwire.application import (
    CodeMap,
    CodeValidationError,
    CodeViolation,
    SourceOrdinaryPropertyPayload,
    SourcePropertyPayloadKind,
)

from .base import TupleEnumCase


class TestMembership(TupleEnumCase):
    def test_ordinary_fields_do_not_acquire_enum_payloads(self, native_language: str) -> None:
        code_map = self.example_map(native_language)
        properties = self.example_properties(code_map, "ExampleOrdinary")
        if native_language == "ruby":
            assert not properties
            assert {
                value.name
                for value in code_map.extraction.files["example.rb"].values
                if value.name.startswith("ExampleOrdinary.")
            } == {"ExampleOrdinary.EXAMPLE_INT", "ExampleOrdinary.EXAMPLE_STRING"}
            return
        assert {item.name for item in properties} == {"EXAMPLE_INT", "EXAMPLE_STRING"}
        assert all(item.payload.kind is SourcePropertyPayloadKind.ORDINARY for item in properties)
        assert all(origin.kind.value != "enum_member" for item in properties for origin in item.origins)

    def test_ruby_enum_named_superclass_and_constants_do_not_invent_enum_membership(self, native_enum: CodeMap) -> None:
        if native_enum.producer.extractor.language != "ruby":
            self.assert_native_members(native_enum)
            return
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

    def test_shadowed_python_enum_is_ordinary_even_after_scanning_real_enums(self, native_enum: CodeMap) -> None:
        if native_enum.producer.extractor.language != "python":
            self.assert_native_members(native_enum)
            return
        first = self.example_map("python")
        shadow = first.extraction.files["example_shadow.py"]
        properties = next(item.properties for item in shadow.declarations if item.name == "ExampleValues")
        assert {item.name for item in properties} == {"EXAMPLE_INT", "EXAMPLE_STRING"}
        assert all(item.payload.kind is SourcePropertyPayloadKind.ORDINARY for item in properties)
        assert self.example_map("python") == first

    def test_python_ignored_private_descriptor_and_annotation_members_are_not_enums(self, native_enum: CodeMap) -> None:
        if native_enum.producer.extractor.language != "python":
            self.assert_native_members(native_enum)
            return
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
            ("ruby", "ExampleValues"),
        ),
    )
    def test_public_enum_property_rejects_ordinary_payload(self, language: str, owner: str) -> None:
        properties = self.example_properties(self.example_map(language), owner)
        if language == "ruby":
            assert {item.name for item in properties} == {"@example_int", "@example_string"}
            assert all(item.payload.kind is SourcePropertyPayloadKind.ORDINARY for item in properties)
            return
        member = next(item for item in properties if item.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER)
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
            ("ruby", "ExampleValues"),
        ),
    )
    def test_public_ordinary_property_rejects_an_enum_payload(self, language: str, owner: str) -> None:
        code_map = self.example_map(language)
        if language == "ruby":
            ordinary = self.example_properties(code_map, owner)[0]
            assert ordinary.payload.kind is SourcePropertyPayloadKind.ORDINARY
            candidates = self.example_properties(self.example_map("java"), owner)
        else:
            ordinary = self.example_properties(code_map, "ExampleOrdinary")[0]
            candidates = self.example_properties(code_map, owner)
        member = next(item for item in candidates if item.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER)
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
