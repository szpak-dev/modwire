import pytest

from modwire.application import (
    CapabilityStatus,
    CodeMap,
    SourceClassProperty,
    SourcePropertyPayloadKind,
    SourceTypeKind,
)

from ..base_test import ApplicationTestCase


class TupleEnumCase(ApplicationTestCase):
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

    @pytest.fixture(scope="module")
    def native_enum(self, native_language: str) -> CodeMap:
        return self.example_map(native_language)

    def assert_native_members(self, result: CodeMap) -> None:
        language = result.producer.extractor.language
        ordinary = self.example_properties(result, "ExampleOrdinary")
        assert all(item.payload.kind is SourcePropertyPayloadKind.ORDINARY for item in ordinary)
        owner = "ExampleStrings" if language == "php" else "ExampleValues"
        properties = self.example_properties(result, owner)
        assert properties
        members = {
            p.name: p.payload.backing_type.root.form
            for p in properties
            if p.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
        }
        if language == "ruby":
            assert not members
            assert {p.name for p in properties} == {"@example_int", "@example_string"}
        elif language == "java":
            assert set(members) == {"EXAMPLE_FIRST", "EXAMPLE_SECOND"}
            assert all(form.kind is SourceTypeKind.ABSENT for form in members.values())
        elif language == "php":
            assert set(members) == {"EXAMPLE_VALUE"}
            assert members["EXAMPLE_VALUE"].name == "string"
        else:
            assert members["EXAMPLE_STRING"].name == ("str" if language == "python" else "string")
            assert members["EXAMPLE_INT"].name == ("int" if language == "python" else "number")
        assert not any(p.is_optional for p in properties if p.name in members)

    def assert_tuple_boundary(self, result: CodeMap) -> None:
        profile = result.producer.extractor
        if profile.language in ("python", "typescript"):
            parameters = next(iter(result.extraction.files.values())).functions[0].parameters
            assert parameters[2].type.root.form.kind is SourceTypeKind.TUPLE
            assert parameters[2].type.root.form.element_mode.value == "repeated"
            assert profile.type_forms[SourceTypeKind.ARRAY].value == (
                "unsupported" if profile.language == "python" else "supported"
            )
            return
        assert profile.type_forms[SourceTypeKind.TUPLE] is CapabilityStatus.UNSUPPORTED
        assert profile.tuple_element_modes == {"fixed": "unsupported", "repeated": "unsupported"}
        assert result.extraction.files
        assert not any(
            SourceTypeKind.TUPLE in result.type_kinds(p.type)
            for source in result.extraction.files.values()
            for owner in source.declarations
            for p in owner.properties
        )
