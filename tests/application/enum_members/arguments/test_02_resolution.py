from modwire.application import (
    CodeMap,
    FileId,
    SourceTypeKind,
)

from .base import EnumArgumentCase


class TestResolution(EnumArgumentCase):
    def test_python_ordinary_ignored_and_ambiguous_names_cannot_impersonate_enum_members(
        self, argument_map: CodeMap
    ) -> None:
        language = argument_map.producer.extractor.language
        if language not in ("python", "typescript"):
            self.assert_unsupported_arguments(argument_map)
            return
        if language != "python":
            self.assert_partial_reference(argument_map)
            return
        root = self.project(self.fixture_files("behavioral/application/21_enum_type_arguments/ambiguous"))
        code_map = self.application.generate_map("python", root, self.scan_policy())
        observed = self.property_type(code_map, "example_partial")
        assert [leaf.form.kind for leaf in observed.root.children] == [SourceTypeKind.UNSUPPORTED] * 3 + [
            SourceTypeKind.ENUM_MEMBER
        ]
        assert [item.node_path for item in observed.limitations] == [(0,), (1,), (2,)]
        assert observed.root.children[3].form == self.member(code_map, "ExampleEnum", "EXAMPLE_REAL")

    def test_python_shadowed_enum_and_field_default_cannot_supply_a_literal_target(self, argument_map: CodeMap) -> None:
        language = argument_map.producer.extractor.language
        if language not in ("python", "typescript"):
            self.assert_unsupported_arguments(argument_map)
            return
        if language != "python":
            self.assert_partial_reference(argument_map)
            return
        root = self.project(self.fixture_files("behavioral/application/21_enum_type_arguments/shadowed"))
        code_map = self.application.generate_map("python", root, self.scan_policy())
        annotation = self.property_type(code_map, "example_default")
        assert annotation.root.children[0].form == self.member(code_map, "ExampleMode", "EXAMPLE_FIRST")
        (shadow,) = self.declaration(code_map, "ExampleShadow").properties
        assert shadow.type.root.children[0].form.kind is SourceTypeKind.UNSUPPORTED
        assert [item.node_path for item in shadow.type.limitations] == [(0,)]

    def test_typescript_illegal_member_type_arguments_do_not_erase_a_valid_alternative(
        self, argument_map: CodeMap
    ) -> None:
        language = argument_map.producer.extractor.language
        if language not in ("python", "typescript"):
            self.assert_unsupported_arguments(argument_map)
            return
        if language != "typescript":
            self.assert_partial_reference(argument_map)
            return
        root = self.project(self.fixture_files("behavioral/application/21_enum_type_arguments/illegal_arguments"))
        code_map = self.application.generate_map("typescript", root, self.scan_policy())
        observed = self.property_type(code_map, "example_partial")
        invalid, valid = observed.root.children
        assert invalid.form.kind is SourceTypeKind.UNSUPPORTED
        assert valid.form == self.member(code_map, "ExampleMode", "EXAMPLE_SECOND")
        (limitation,) = observed.limitations
        assert limitation.node_path == (0,)
        assert limitation.syntax.expression == "ExampleMode.EXAMPLE_FIRST<number>"

    def test_typescript_alias_of_merged_enum_points_to_the_declaring_owner(self, argument_map: CodeMap) -> None:
        language = argument_map.producer.extractor.language
        if language not in ("python", "typescript"):
            self.assert_unsupported_arguments(argument_map)
            return
        if language != "typescript":
            self.assert_partial_reference(argument_map)
            return
        root = self.project(self.fixture_files("behavioral/application/21_enum_type_arguments/merged_alias"))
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

    def assert_partial_reference(self, argument_map: CodeMap) -> None:
        partial = self.property_type(argument_map, "example_partial")
        (group,) = partial.root.children
        left, missing, right = group.children
        assert left.form == self.member(argument_map, "ExampleFirst", "EXAMPLE_END")
        assert missing.form.kind is SourceTypeKind.UNSUPPORTED
        assert [gap.node_path for gap in partial.limitations] == [(0, 1)]
        assert right.form == self.member(argument_map, "ExampleSecond", "EXAMPLE_START")
