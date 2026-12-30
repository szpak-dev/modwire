from modwire.application import (
    CodeMap,
    SourcePropertyPayloadKind,
    SourceTypeKind,
    SourceTypeSyntaxKind,
)

from .base import TupleEnumCase


class TestImplicitMembers(TupleEnumCase):
    def test_large_implicit_typescript_enum_preserves_every_member(self, native_enum: CodeMap) -> None:
        if native_enum.producer.extractor.language != "typescript":
            self.assert_native_members(native_enum)
            return
        count = 10_000
        names = tuple(f"EXAMPLE_{index}" for index in range(count))
        template = self.fixture_source("behavioral/application/17_tuple_enum/large/example.ts.template")
        self.write_files({"example.ts": template.replace("@MEMBERS@", ", ".join(names))})
        code_map = self.application.generate_map("typescript", self.workspace, self.scan_policy())
        members = self.example_properties(code_map, "ExampleValues")
        assert tuple(item.name for item in members) == names
        for member in members:
            assert member.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
            assert member.payload.backing_type.root.form.kind is SourceTypeKind.NAMED
            assert member.payload.backing_type.root.form.name == "number"
            assert not member.payload.backing_type.limitations

    def test_typescript_implicit_enum_backing_keeps_local_uncertainty_and_numeric_resets(
        self, native_enum: CodeMap
    ) -> None:
        if native_enum.producer.extractor.language != "typescript":
            self.assert_native_members(native_enum)
            return
        self.write_files(self.fixture_files("behavioral/application/17_tuple_enum/numeric_reset"))
        code_map = self.application.generate_map("typescript", self.workspace, self.scan_policy())
        members = {item.name: item for item in self.example_properties(code_map, "ExampleValues")}
        for name in ("EXAMPLE_AFTER_STRING", "EXAMPLE_AFTER_DYNAMIC"):
            member = members[name]
            assert member.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
            backing = member.payload.backing_type
            assert backing.root.form.kind is SourceTypeKind.UNSUPPORTED
            assert len(backing.limitations) == 1
            assert backing.limitations[0].node_path == ()
            assert backing.limitations[0].syntax.kind is SourceTypeSyntaxKind.OBSERVED
            assert backing.limitations[0].syntax.expression == name
        for member in (
            members["EXAMPLE_RESET"],
            members["EXAMPLE_NEXT"],
            *self.example_properties(code_map, "ExampleOther"),
        ):
            assert member.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
            backing = member.payload.backing_type
            assert backing.root.form.kind is SourceTypeKind.NAMED
            assert backing.root.form.name == "number"
            assert not backing.limitations
