import pytest

from modwire.application import (
    CacheStage,
    CodeMap,
    ModwireApplication,
    SourceMemberKind,
    SourcePropertyOriginKind,
    SourcePropertyPayloadKind,
    SourceTypeKind,
)

from .base import TupleEnumCase


class TestBackingTypes(TupleEnumCase):
    @pytest.fixture(scope="module")
    def backing_examples(self) -> dict[str, CodeMap]:
        return {name: self.example_map(name) for name in self.application.supported_languages()}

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
            ("php", "ExampleUnits", {"EXAMPLE_VALUE": "absent"}),
            ("java", "ExampleValues", {"EXAMPLE_FIRST": "absent", "EXAMPLE_SECOND": "absent"}),
            ("ruby", "ExampleValues", {}),
        ),
    )
    def test_enum_members_keep_nominal_owner_separate_from_backing_types(
        self, language: str, owner: str, expected: dict[str, str], backing_examples: dict[str, CodeMap]
    ) -> None:
        properties = {item.name: item for item in self.example_properties(backing_examples[language], owner)}
        if language == "ruby":
            assert set(properties) == {"@example_int", "@example_string"}
            assert all(prop.payload.kind is SourcePropertyPayloadKind.ORDINARY for prop in properties.values())
            return
        if "absent" in expected.values():
            assert {
                name for name, item in properties.items() if item.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
            } == set(expected)
        for name, backing in expected.items():
            member = properties[name]
            assert member.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
            assert member.type.root.form.kind is SourceTypeKind.NAMED
            assert member.type.root.form.name.split(".")[-1] == owner
            assert member.owner_declaration_id.qualified_name.split(".")[-1] == owner
            if backing == "absent":
                assert member.payload.backing_type.root.form.kind is SourceTypeKind.ABSENT
            else:
                assert member.payload.backing_type.root.form.kind is SourceTypeKind.NAMED
                assert member.payload.backing_type.root.form.name == backing
            assert not member.payload.backing_type.limitations
            assert {origin.kind.value for origin in member.origins} == {"enum_member"}

    def test_python_dynamic_enum_backing_has_explicit_limitations(self, native_enum: CodeMap) -> None:
        if native_enum.producer.extractor.language != "python":
            self.assert_native_members(native_enum)
            return
        properties = {item.name: item for item in self.example_properties(self.example_map("python"), "ExampleValues")}
        for name in ("EXAMPLE_AUTO", "EXAMPLE_FORCED"):
            member = properties[name]
            assert member.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
            assert member.payload.backing_type.root.form.kind is SourceTypeKind.UNSUPPORTED
            assert tuple(item.node_path for item in member.payload.backing_type.limitations) == ((),)

    def test_python_nullable_enum_backing_does_not_make_members_optional(self, native_enum: CodeMap) -> None:
        if native_enum.producer.extractor.language != "python":
            self.assert_native_members(native_enum)
            return
        root = self.repository / "tests/fixtures/code_map/tuple_enum/python"
        code_map = self.application.generate_map("python", root, self.scan_policy())
        members = self.example_properties(code_map, "ExampleValues")
        assert {item.name for item in members} == {"EXAMPLE_NONE", "EXAMPLE_STRING", "EXAMPLE_INTEGER"}
        assert all(
            item.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER and not item.is_optional for item in members
        )
        ordinary = self.example_properties(code_map, "ExampleOrdinary")
        assert ordinary[0].is_optional
        config = self.application.configure({"shape": {"realms": [{"name": "example", "match": "*"}]}})
        queryable = self.application.generate_queryable_map("python", root, self.scan_policy())
        report = next(
            item
            for item in self.application.analyze(queryable, config)
            if item.metadata.id == "architecture.violations.shape"
        )
        serialized = report.model_dump_json()
        assert serialized.count('"rule_name":"allow_optional_class_properties"') == 1
        assert "EXAMPLE_NONE" not in serialized and "EXAMPLE_STRING" not in serialized

    @pytest.mark.parametrize(
        ("language", "order", "receiver", "variant"),
        (
            *(
                ("python", order, receiver, variant)
                for order in ("method_first", "member_first")
                for receiver in ("self", "cls")
                for variant in ("integer", "nullable", "inferred")
            ),
            ("java", "enum_first", "this", "field"),
            ("php", "enum_first", "this", "field"),
            ("typescript", "enum_first", "this", "field"),
            ("ruby", "constant_first", "self", "instance_write"),
        ),
    )
    def test_python_enum_and_same_named_receiver_writes_keep_separate_evidence(
        self, language: str, order: str, receiver: str, variant: str
    ) -> None:
        base = "behavioral/application/17_tuple_enum/receiver"
        if language != "python":
            root = self.repository / "tests/fixtures" / base / language
            observed = self.application.generate_map(language, root, self.scan_policy())
            members = self.example_properties(observed, "ExampleValues")
            (ordinary,) = self.example_properties(observed, "ExampleReceiver")
            assert ordinary.payload.kind is SourcePropertyPayloadKind.ORDINARY
            assert ordinary.member_kind is SourceMemberKind.INSTANCE
            assert [
                method.name
                for source in observed.extraction.files.values()
                for decl in source.declarations
                for method in decl.methods
            ] == ["example"]
            if variant == "instance_write":
                assert not members
                assert ordinary.name == "@EXAMPLE"
                assert tuple(origin.kind for origin in ordinary.origins) == (SourcePropertyOriginKind.INSTANCE_WRITE,)
                assert tuple(item.expression for item in ordinary.assigned_values) == ("2",)
            else:
                (member,) = members
                assert member.name == ordinary.name == "EXAMPLE"
                assert member.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
                assert member.member_kind is SourceMemberKind.STATIC
                assert member.owner_declaration_id != ordinary.owner_declaration_id
                assert tuple(origin.kind for origin in member.origins) == (SourcePropertyOriginKind.ENUM_MEMBER,)
                assert tuple(origin.kind for origin in ordinary.origins) == (SourcePropertyOriginKind.FIELD,)
            assert CodeMap.model_validate_json(observed.to_json()) == observed
            return
        write_kind = SourceMemberKind.INSTANCE if receiver == "self" else SourceMemberKind.STATIC
        value, backing = ("None", "None") if variant == "nullable" else ("1", "int")
        fixture = f"{base}/{order}/{receiver}_{variant}.py"
        self.write_files({"example.py": self.fixture_source(fixture)})
        code_map = self.application.generate_map("python", self.workspace, self.scan_policy())
        properties = self.example_properties(code_map, "ExampleValues")
        assert len(properties) == 2
        members = {item.payload.kind: item for item in properties}
        assert set(members) == {SourcePropertyPayloadKind.ENUM_MEMBER, SourcePropertyPayloadKind.ORDINARY}
        enum_member = members[SourcePropertyPayloadKind.ENUM_MEMBER]
        ordinary = members[SourcePropertyPayloadKind.ORDINARY]
        assert enum_member.member_kind is SourceMemberKind.STATIC
        assert ordinary.member_kind is write_kind
        assert enum_member.name == ordinary.name == "EXAMPLE"
        assert enum_member.owner_declaration_id == ordinary.owner_declaration_id
        assert enum_member.declaration_id != ordinary.declaration_id
        assert enum_member.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
        assert not enum_member.is_optional
        assert enum_member.type.root.form.kind is SourceTypeKind.NAMED
        assert enum_member.type.root.form.name == "ExampleValues"
        assert enum_member.payload.backing_type.root.form.kind is SourceTypeKind.NAMED
        assert enum_member.payload.backing_type.root.form.name == backing
        assert tuple(item.kind for item in enum_member.origins) == (SourcePropertyOriginKind.ENUM_MEMBER,)
        assert tuple(item.expression for item in enum_member.assigned_values) == (value,)
        assert ordinary.payload.kind is SourcePropertyPayloadKind.ORDINARY
        assert tuple(item.kind for item in ordinary.origins) == (SourcePropertyOriginKind.INSTANCE_WRITE,) * 2
        assert tuple(item.expression for item in ordinary.assigned_values) == ("2", "3")
        assert CodeMap.model_validate_json(code_map.to_json()) == code_map
        options = self.cache_options("example-enum-receiver-writes")
        cold = self.application.generate_map_cached_with_diagnostics(
            "python", self.workspace, self.scan_policy(), options
        )
        warm = ModwireApplication.create().generate_map_cached_with_diagnostics(
            "python", self.workspace, self.scan_policy(), options
        )
        assert cold.value == code_map == warm.value
        assert cold.outcome(CacheStage.CODE_MAP).stored == 1
        assert warm.outcome(CacheStage.CODE_MAP).hits == 1
