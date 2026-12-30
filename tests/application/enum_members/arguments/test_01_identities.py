from dataclasses import replace

import pytest
from pydantic import ValidationError

from modwire.application import (
    CodeMap,
    CodeValidationError,
    CodeViolation,
    FileId,
    SourceTypeNode,
)

from .base import EnumArgumentCase


class TestIdentities(EnumArgumentCase):
    @pytest.mark.parametrize("attack", ("wrong_owner", "ordinary_property", "foreign_file", "old_digest", "ordinal"))
    def test_map_rejects_one_forged_leaf_among_valid_siblings(self, argument_map: CodeMap, attack: str) -> None:
        language = argument_map.producer.extractor.language
        if language not in ("python", "typescript"):
            self.assert_unsupported_arguments(argument_map)
            return
        document = argument_map.model_dump(mode="json")
        source_id = "example.py" if language == "python" else "example.ts"
        fields = next(
            d for d in document["extraction"]["files"][source_id]["declarations"] if d["name"] == "ExampleFields"
        )
        many = next(p for p in fields["properties"] if p["name"] == "example_many")
        form = many["type"]["root"]["children"][1]["form"]
        if attack == "wrong_owner":
            form["owner_declaration_id"] = many["type"]["root"]["children"][0]["form"]["owner_declaration_id"]
        elif attack == "ordinary_property":
            form["owner_declaration_id"] = fields["declaration_id"]
            form["member_declaration_id"] = many["declaration_id"]
        elif attack == "foreign_file":
            form["member_declaration_id"]["source_id"] = "example_consumer.py"
        elif attack == "old_digest":
            form["member_declaration_id"]["content_digest"] = "0" * 64
        else:
            form["member_declaration_id"]["ordinal"] += 1
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(document)
        assert error.value.violation is CodeViolation.UNKNOWN_ENUM_MEMBER_REFERENCE

    @pytest.mark.parametrize(
        "language,owner_name,property_name",
        (
            ("python", "ExampleOrdinary", "EXAMPLE_INT"),
            ("typescript", "ExampleOrdinary", "EXAMPLE_INT"),
            ("java", "ExampleValues", "EXAMPLE_INT"),
            ("php", "ExampleOrdinary", "EXAMPLE_INT"),
            ("ruby", "ExampleValues", "@example_int"),
        ),
    )
    def test_map_loader_rejects_an_ordinary_property_tagged_as_an_enum_reference(
        self, language: str, owner_name: str, property_name: str
    ) -> None:
        original = self.application.generate_map(
            language, self.repository / "tests/fixtures/tuple_enum" / language, self.scan_policy()
        )
        document = original.model_dump(mode="json")
        owner = next(
            item
            for source in document["extraction"]["files"].values()
            for item in source["declarations"]
            if item["declaration_id"]["qualified_name"].split(".")[-1] == owner_name
        )
        ordinary = next(prop for prop in owner["properties"] if prop["name"] == property_name)
        ordinary["type"] = {
            "root": {
                "form": {
                    "kind": "enum_member",
                    "owner_declaration_id": owner["declaration_id"],
                    "member_declaration_id": ordinary["declaration_id"],
                },
                "children": [],
            },
            "limitations": [],
        }
        if language in ("php", "java", "ruby"):
            with pytest.raises(CodeValidationError) as unsupported:
                CodeMap.model_validate(document)
            assert unsupported.value.violation is CodeViolation.OBSERVED_TYPE_WITH_UNSUPPORTED_CAPABILITY
            document["producer"]["extractor"]["type_forms"]["enum_member"] = "partial"
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(document)
        assert error.value.violation is CodeViolation.UNKNOWN_ENUM_MEMBER_REFERENCE

    @pytest.mark.parametrize("field", ("owner_declaration_id", "member_declaration_id"))
    def test_leaf_requires_both_identities(self, argument_map: CodeMap, field: str) -> None:
        language = argument_map.producer.extractor.language
        if language not in ("python", "typescript"):
            self.assert_unsupported_arguments(argument_map)
            return
        form = self.member(argument_map, "ExampleFirst", "EXAMPLE_END").model_dump(mode="json")
        del form[field]
        with pytest.raises(ValidationError) as error:
            SourceTypeNode.model_validate({"form": form, "children": []})
        assert any(item["type"] == "missing" and item["loc"][-1] == field for item in error.value.errors())

    def test_enum_member_cannot_hide_a_child_type(self, argument_map: CodeMap) -> None:
        language = argument_map.producer.extractor.language
        if language not in ("python", "typescript"):
            self.assert_unsupported_arguments(argument_map)
            return
        node = self.property_type(argument_map, "example_single").root
        if language == "python":
            node = node.children[0]
        with pytest.raises(CodeValidationError) as error:
            SourceTypeNode(form=node.form, children=(node,))
        assert error.value.violation is CodeViolation.INVALID_TYPE_ARITY

    @pytest.mark.parametrize("slot", ("return_type", "relation_target"))
    def test_copied_file_checks_new_cross_file_reference_against_exact_capture(
        self, argument_map: CodeMap, slot: str
    ) -> None:
        language = argument_map.producer.extractor.language
        if language not in ("python", "typescript"):
            self.assert_unsupported_arguments(argument_map)
            return
        if language == "typescript":
            (source,) = argument_map.extraction.files.values()
            assert not source.functions and not source.declaration_relations
            node = self.property_type(argument_map, "example_single").root
            assert node.form == self.member(argument_map, "ExampleFirst", "EXAMPLE_END")
            return
        file_id = FileId("example_consumer.py")
        observed = self.property_type(argument_map, "example_single")
        member = self.member(argument_map, "ExampleFirst", "EXAMPLE_END")

        with pytest.raises(CodeValidationError) as error:
            self.with_target(argument_map, slot, replace(member.member_declaration_id, content_digest="0" * 64))
        assert error.value.violation is CodeViolation.UNKNOWN_ENUM_MEMBER_REFERENCE
        valid = self.with_target(argument_map, slot, member.member_declaration_id)
        changed = valid.extraction.files[file_id]
        actual = (
            changed.functions[0].return_type if slot == "return_type" else changed.declaration_relations[0].target_type
        )
        assert actual == observed
        assert CodeMap.model_validate_json(valid.to_json()) == valid
