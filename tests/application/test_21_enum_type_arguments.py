from dataclasses import replace
from pathlib import Path

import pytest
from pydantic import ValidationError

from modwire.application import (
    CacheStage,
    CodeMap,
    CodeValidationError,
    CodeViolation,
    DeclarationIdentity,
    FileId,
    ModwireApplication,
    SourceDeclaration,
    SourceEnumMemberTypeForm,
    SourceTypeKind,
    SourceTypeLimitationKind,
    SourceTypeNode,
    SourceTypeObservation,
    SourceTypeSyntaxKind,
)

from .base_test import ApplicationTestCase


class TestEnumTypeArguments(ApplicationTestCase):
    def fixture_root(self, language: str) -> Path:
        return self.repository / "tests/fixtures/enum_type_arguments" / language

    @pytest.fixture
    def python_map(self) -> CodeMap:
        return self.application.generate_map("python", self.fixture_root("python"), self.scan_policy())

    def declaration(self, code_map: CodeMap, name: str) -> SourceDeclaration:
        return next(d for source in code_map.extraction.files.values() for d in source.declarations if d.name == name)

    def property_type(self, code_map: CodeMap, name: str) -> SourceTypeObservation:
        return next(p.type for p in self.declaration(code_map, "ExampleFields").properties if p.name == name)

    def member(self, code_map: CodeMap, owner: str, name: str) -> SourceEnumMemberTypeForm:
        declaration = self.declaration(code_map, owner)
        member = next(p for p in declaration.properties if p.name == name)
        return SourceEnumMemberTypeForm(
            kind=SourceTypeKind.ENUM_MEMBER,
            owner_declaration_id=declaration.declaration_id,
            member_declaration_id=member.declaration_id,
        )

    @pytest.mark.parametrize("attack", ("wrong_owner", "ordinary_property", "foreign_file", "old_digest", "ordinal"))
    def test_map_rejects_one_forged_leaf_among_valid_siblings(self, python_map: CodeMap, attack: str) -> None:
        document = python_map.model_dump(mode="json")
        fields = next(
            d for d in document["extraction"]["files"]["example.py"]["declarations"] if d["name"] == "ExampleFields"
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
        (source,) = document["extraction"]["files"].values()
        owner = next(
            item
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
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(document)
        assert error.value.violation is CodeViolation.UNKNOWN_ENUM_MEMBER_REFERENCE

    @pytest.mark.parametrize("field", ("owner_declaration_id", "member_declaration_id"))
    def test_leaf_requires_both_identities(self, python_map: CodeMap, field: str) -> None:
        form = self.member(python_map, "ExampleFirst", "EXAMPLE_END").model_dump(mode="json")
        del form[field]
        with pytest.raises(ValidationError) as error:
            SourceTypeNode.model_validate({"form": form, "children": []})
        assert any(item["type"] == "missing" and item["loc"][-1] == field for item in error.value.errors())

    def test_enum_member_cannot_hide_a_child_type(self, python_map: CodeMap) -> None:
        node = self.property_type(python_map, "example_single").root.children[0]
        with pytest.raises(CodeValidationError) as error:
            SourceTypeNode(form=node.form, children=(node,))
        assert error.value.violation is CodeViolation.INVALID_TYPE_ARITY

    def with_target(self, python_map: CodeMap, slot: str, identity: DeclarationIdentity) -> CodeMap:
        file_id = FileId("example_consumer.py")
        consumer = python_map.extraction.files[file_id]
        observed = self.property_type(python_map, "example_single")
        member = self.member(python_map, "ExampleFirst", "EXAMPLE_END")
        reference = member.model_copy(update={"member_declaration_id": identity})
        result = SourceTypeObservation(
            root=observed.root.model_copy(update={"children": (SourceTypeNode(form=reference, children=()),)}),
            limitations=(),
        )
        if slot == "return_type":
            (function,) = consumer.functions
            changed = consumer.model_copy(update={"functions": (function.model_copy(update={"return_type": result}),)})
        else:
            (relation,) = consumer.declaration_relations
            changed = consumer.model_copy(update={"declaration_relations": (replace(relation, target_type=result),)})
        extraction = python_map.extraction.model_copy(
            update={"files": {**python_map.extraction.files, file_id: changed}}
        )
        return CodeMap.model_validate(python_map.model_copy(update={"extraction": extraction}))

    @pytest.mark.parametrize("slot", ("return_type", "relation_target"))
    def test_copied_file_checks_new_cross_file_reference_against_exact_capture(
        self, python_map: CodeMap, slot: str
    ) -> None:
        file_id = FileId("example_consumer.py")
        observed = self.property_type(python_map, "example_single")
        member = self.member(python_map, "ExampleFirst", "EXAMPLE_END")

        with pytest.raises(CodeValidationError) as error:
            self.with_target(python_map, slot, replace(member.member_declaration_id, content_digest="0" * 64))
        assert error.value.violation is CodeViolation.UNKNOWN_ENUM_MEMBER_REFERENCE
        valid = self.with_target(python_map, slot, member.member_declaration_id)
        changed = valid.extraction.files[file_id]
        actual = (
            changed.functions[0].return_type if slot == "return_type" else changed.declaration_relations[0].target_type
        )
        assert actual == observed
        assert CodeMap.model_validate_json(valid.to_json()) == valid

    def test_python_ordinary_ignored_and_ambiguous_names_cannot_impersonate_enum_members(self) -> None:
        root = self.project(
            {
                "example.py": (
                    "from enum import Enum\nfrom typing import Literal\n"
                    "class ExampleEnum(Enum):\n"
                    "    _ignore_ = 'EXAMPLE_IGNORED'\n    EXAMPLE_IGNORED = 0\n"
                    "    EXAMPLE_DUP = 1\n    EXAMPLE_DUP = 2\n    EXAMPLE_REAL = 3\n"
                    "class ExampleOrdinary:\n    EXAMPLE_REAL = 3\n"
                    "class ExampleFields:\n"
                    "    example_partial: Literal[ExampleOrdinary.EXAMPLE_REAL, ExampleEnum.EXAMPLE_IGNORED, "
                    "ExampleEnum.EXAMPLE_DUP, ExampleEnum.EXAMPLE_REAL]\n"
                )
            }
        )
        code_map = self.application.generate_map("python", root, self.scan_policy())
        observed = self.property_type(code_map, "example_partial")
        assert [leaf.form.kind for leaf in observed.root.children] == [SourceTypeKind.UNSUPPORTED] * 3 + [
            SourceTypeKind.ENUM_MEMBER
        ]
        assert [item.node_path for item in observed.limitations] == [(0,), (1,), (2,)]
        assert observed.root.children[3].form == self.member(code_map, "ExampleEnum", "EXAMPLE_REAL")

    def test_python_shadowed_enum_and_field_default_cannot_supply_a_literal_target(self) -> None:
        root = self.project(
            {
                "example.py": (
                    "from enum import Enum\nfrom typing import Literal\nfrom pydantic import Field\n"
                    "class ExampleMode(Enum):\n    EXAMPLE_FIRST = 1\n    EXAMPLE_SECOND = 2\n"
                    "class ExampleFields:\n"
                    "    example_default: Literal[ExampleMode.EXAMPLE_FIRST] = "
                    "Field(default=ExampleMode.EXAMPLE_SECOND)\n"
                    "class ExampleShadow[ExampleMode]:\n"
                    "    example_shadow: Literal[ExampleMode.EXAMPLE_FIRST]\n"
                )
            }
        )
        code_map = self.application.generate_map("python", root, self.scan_policy())
        annotation = self.property_type(code_map, "example_default")
        assert annotation.root.children[0].form == self.member(code_map, "ExampleMode", "EXAMPLE_FIRST")
        (shadow,) = self.declaration(code_map, "ExampleShadow").properties
        assert shadow.type.root.children[0].form.kind is SourceTypeKind.UNSUPPORTED
        assert [item.node_path for item in shadow.type.limitations] == [(0,)]

    def test_typescript_illegal_member_type_arguments_do_not_erase_a_valid_alternative(self) -> None:
        root = self.project(
            {
                "example.ts": (
                    "enum ExampleMode { EXAMPLE_FIRST, EXAMPLE_SECOND }\n"
                    "interface ExampleFields {\n"
                    "  example_partial: ExampleMode.EXAMPLE_FIRST<number> | ExampleMode.EXAMPLE_SECOND;\n}\n"
                )
            }
        )
        code_map = self.application.generate_map("typescript", root, self.scan_policy())
        observed = self.property_type(code_map, "example_partial")
        invalid, valid = observed.root.children
        assert invalid.form.kind is SourceTypeKind.UNSUPPORTED
        assert valid.form == self.member(code_map, "ExampleMode", "EXAMPLE_SECOND")
        (limitation,) = observed.limitations
        assert limitation.node_path == (0,)
        assert limitation.syntax.expression == "ExampleMode.EXAMPLE_FIRST<number>"

    def test_typescript_alias_of_merged_enum_points_to_the_declaring_owner(self) -> None:
        root = self.project(
            {
                "example.ts": (
                    "namespace ExampleScope {\n"
                    "  export enum ExampleMode { EXAMPLE_FIRST }\n"
                    "  export enum ExampleMode { EXAMPLE_SECOND = 2 }\n"
                    "  export type ExampleOrdinary = number;\n}\n"
                    "import ExampleAlias = ExampleScope.ExampleMode;\n"
                    "interface ExampleFields {\n"
                    "  example_many: ExampleScope.ExampleMode.EXAMPLE_FIRST | ExampleAlias.EXAMPLE_SECOND;\n"
                    "  example_ordinary: ExampleScope.ExampleOrdinary;\n}\n"
                )
            }
        )
        code_map = self.application.generate_map("typescript", root, self.scan_policy())
        owners = {
            prop.name: (owner.declaration_id, prop.declaration_id)
            for owner in code_map.extraction.files[FileId("example.ts")].declarations
            if owner.name == "ExampleMode"
            for prop in owner.properties
        }
        first, second = self.property_type(code_map, "example_many").root.children
        assert owners["EXAMPLE_FIRST"][0] != owners["EXAMPLE_SECOND"][0]
        for leaf, name in ((first, "EXAMPLE_FIRST"), (second, "EXAMPLE_SECOND")):
            assert leaf.form.kind is SourceTypeKind.ENUM_MEMBER
            assert (leaf.form.owner_declaration_id, leaf.form.member_declaration_id) == owners[name]
        ordinary = self.property_type(code_map, "example_ordinary").root.form
        assert ordinary.kind is SourceTypeKind.NAMED and ordinary.name == "ExampleScope.ExampleOrdinary"

    @pytest.mark.parametrize("language", ("python", "typescript"))
    def test_reopened_cache_and_json_preserve_order_repetition_and_localized_gaps(self, language: str) -> None:
        root = self.fixture_root(language)
        cache = self.cache_options("example-member-arguments")
        expected = self.application.generate_map(language, root, self.scan_policy())
        cold = self.application.generate_map_cached(language, root, self.scan_policy(), cache)
        warm = ModwireApplication.create().generate_map_cached_with_diagnostics(
            language, root, self.scan_policy(), cache
        )
        restored = CodeMap.model_validate_json(warm.value.to_json())
        assert warm.outcome(CacheStage.CODE_MAP).hits == 1
        assert restored == warm.value == cold == expected

        first = self.member(restored, "ExampleFirst", "EXAMPLE_START")
        second = self.member(restored, "ExampleSecond", "EXAMPLE_START")
        end = self.member(restored, "ExampleFirst", "EXAMPLE_END")
        single = self.property_type(restored, "example_single")
        if language == "python":
            assert single.root.form.kind is SourceTypeKind.NAMED and single.root.form.name == "ExampleLiteral"
            (leaf,) = single.root.children
        else:
            leaf = single.root
        assert leaf.form == end and leaf.children == () and single.limitations == ()
        many = self.property_type(restored, "example_many")
        assert [child.form for child in many.root.children] == [second, first, second]
        assert many.limitations == ()
        partial = self.property_type(restored, "example_partial")
        (group,) = partial.root.children
        left, gap, right = group.children
        assert (left.form, gap.form.kind, right.form) == (end, SourceTypeKind.UNSUPPORTED, second)
        (limitation,) = partial.limitations
        assert limitation.node_path == (0, 1)
        assert limitation.reason is SourceTypeLimitationKind.UNSUPPORTED_SYNTAX
        assert limitation.syntax.kind is SourceTypeSyntaxKind.OBSERVED
        assert limitation.syntax.expression == "ExampleFirst.EXAMPLE_MISSING"

    def test_cache_edit_rebinds_surviving_member_and_localizes_removed_member(self) -> None:
        root = self.project(self.fixture_files("enum_type_arguments/python"))
        cache = self.cache_options("example-edited-members")
        original = self.application.generate_map_cached("python", root, self.scan_policy(), cache)
        previous = self.member(original, "ExampleFirst", "EXAMPLE_END")
        path = root / "example.py"
        path.write_text(path.read_text().replace('    EXAMPLE_END = "example_end"\n', ""), encoding="utf-8")
        edited = ModwireApplication.create().generate_map_cached("python", root, self.scan_policy(), cache)
        after = self.property_type(edited, "example_single")
        assert after.root.children[0].form.kind is SourceTypeKind.UNSUPPORTED
        assert [item.node_path for item in after.limitations] == [(0,)]
        surviving = self.property_type(edited, "example_many").root.children[1].form
        assert surviving == self.member(edited, "ExampleFirst", "EXAMPLE_START")
        assert surviving.owner_declaration_id.content_digest != previous.owner_declaration_id.content_digest
