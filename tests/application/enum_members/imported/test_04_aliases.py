from modwire.application import (
    CodeMap,
    FileId,
    SourceDependencyResolution,
    SourceImportedMemberTypeForm,
    SourceTypeKind,
    SourceTypeLimitationKind,
    SourceTypeSyntaxKind,
)

from .base import FIXTURES, ImportedMemberCase


class TestAliases(ImportedMemberCase):
    def test_external_alias_points_at_the_exact_import_even_with_a_local_namesake(
        self, imported_control: CodeMap
    ) -> None:
        if imported_control.producer.extractor.language != "python":
            self.assert_no_imported_evidence(imported_control)
            return
        result = self.scan(self.fixture_files(f"{FIXTURES}/joined"))
        observed = self.observed(result)
        (leaf,) = observed.root.children
        assert leaf.form == SourceImportedMemberTypeForm(
            kind=SourceTypeKind.IMPORTED_MEMBER, import_index=2, owner_name="ExampleMode", member_name="EXAMPLE_FIRST"
        )
        imported = result.extraction.files[FileId("example_consumer.py")].imports[leaf.form.import_index]
        assert imported.path == "example_external"
        assert imported.resolution is SourceDependencyResolution.EXTERNAL
        assert imported.target_file_id is None
        (gap,) = observed.limitations
        assert gap.reason is SourceTypeLimitationKind.UNRESOLVED_MEMBER and gap.node_path == (0,)
        assert gap.syntax.kind is SourceTypeSyntaxKind.OBSERVED
        assert gap.syntax.expression == "ExampleAlias.EXAMPLE_FIRST"
        assert gap.location.start_line == gap.location.end_line == 4

    def test_nested_aliases_and_reexports_preserve_mixed_positions_and_exact_owners(
        self, imported_control: CodeMap
    ) -> None:
        if imported_control.producer.extractor.language != "python":
            self.assert_no_imported_evidence(imported_control)
            return
        result = self.scan(self.fixture_files(f"{FIXTURES}/forwarded"))
        first = self.member(result, "example_first.py", "EXAMPLE_FIRST")
        second = self.member(result, "example_second.py", "EXAMPLE_FIRST")
        assert first != second
        observed = self.observed(result)
        (group,) = observed.root.children
        left, missing, middle, invalid, repeated = group.children
        assert (left.form, middle.form, repeated.form) == (first, second, first)
        assert missing.form == SourceImportedMemberTypeForm(
            kind=SourceTypeKind.IMPORTED_MEMBER,
            import_index=1,
            owner_name="ExamplePublic",
            member_name="EXAMPLE_MISSING",
        )
        assert invalid.form.kind is SourceTypeKind.UNSUPPORTED
        assert [(gap.node_path, gap.reason, gap.syntax.expression) for gap in observed.limitations] == [
            ((0, 1), SourceTypeLimitationKind.UNRESOLVED_MEMBER, "ExampleAlias.EXAMPLE_MISSING"),
            ((0, 3), SourceTypeLimitationKind.UNSUPPORTED_SYNTAX, "example_invalid()"),
        ]
        assert CodeMap.model_validate_json(result.to_json()) == result

    def test_relative_import_links_the_same_member_in_each_public_type_slot(self, imported_control: CodeMap) -> None:
        if imported_control.producer.extractor.language != "python":
            self.assert_no_imported_evidence(imported_control)
            return
        result = self.scan(self.fixture_files(f"{FIXTURES}/relative"))
        source = result.extraction.files[FileId("example_package/example_consumer.py")]
        owner = next(item for item in source.declarations if item.name == "ExampleFields")
        alias = next(item for item in source.declarations if item.name == "ExampleType")
        (function,) = source.functions
        (method,) = owner.methods
        (relation,) = source.declaration_relations
        expected = self.member(result, "example_package/example_provider.py", "EXAMPLE_FIRST")
        for slot in (
            alias.payload.target,
            owner.properties[0].type,
            owner.type_parameters[0].bounds[0],
            function.parameters[0].type,
            function.return_type,
            method.parameters[0].type,
            method.return_type,
        ):
            (leaf,) = slot.root.children
            assert leaf.form == expected
            assert slot.limitations == ()
        assert relation.target_type.root.children[0].children[0].form == expected
        assert relation.target_type.limitations == ()
        assert CodeMap.model_validate_json(result.to_json()) == result
