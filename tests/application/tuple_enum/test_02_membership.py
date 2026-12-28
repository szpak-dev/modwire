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
