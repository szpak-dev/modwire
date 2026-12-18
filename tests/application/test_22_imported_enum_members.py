from pathlib import Path

import pytest
from pydantic import ValidationError

from modwire.application import (
    CacheStage,
    CapabilityStatus,
    CodeMap,
    CodeValidationError,
    CodeViolation,
    FactCapability,
    FileId,
    ModwireApplication,
    ScanPolicy,
    SourceDependencyResolution,
    SourceEnumMemberTypeForm,
    SourceImportedMemberTypeForm,
    SourceParseError,
    SourceTypeKind,
    SourceTypeLimitationKind,
    SourceTypeNode,
    SourceTypeObservation,
    SourceTypeSyntaxKind,
)

from .base_test import ApplicationTestCase

FIXTURES = "behavioral/application/22_imported_enum_members"


@pytest.fixture(scope="module")
def external_map() -> CodeMap:
    root = ApplicationTestCase.repository / "tests/fixtures" / FIXTURES / "external"
    return ModwireApplication.create().generate_map("python", root, ScanPolicy())


class TestImportedEnumMembers(ApplicationTestCase):
    def source(self, name: str) -> str:
        return self.fixture_source(f"{FIXTURES}/{name}.py")

    def scan(self, files: dict[str, str]) -> CodeMap:
        return self.application.generate_map("python", self.project(files), self.scan_policy())

    def observed(self, result: CodeMap) -> SourceTypeObservation:
        source = result.extraction.files[FileId("example_consumer.py")]
        owner = next(item for item in source.declarations if item.name == "ExampleFields")
        (field,) = owner.properties
        return field.type

    def member(self, result: CodeMap, path: str, name: str) -> SourceEnumMemberTypeForm:
        source = result.extraction.files[FileId(path)]
        owner = next(item for item in source.declarations if item.name == "ExampleMode")
        member = next(item for item in owner.properties if item.name == name)
        return SourceEnumMemberTypeForm(
            kind=SourceTypeKind.ENUM_MEMBER,
            owner_declaration_id=owner.declaration_id,
            member_declaration_id=member.declaration_id,
        )

    @pytest.mark.parametrize(
        "field,value",
        (
            ("import_index", -1),
            ("import_index", True),
            ("import_index", "0"),
            ("import_index", 0.0),
            ("owner_name", ""),
            ("member_name", ""),
        ),
    )
    def test_external_reference_rejects_malformed_evidence(self, field: str, value: object) -> None:
        document: dict[str, object] = {
            "kind": "imported_member",
            "import_index": 0,
            "owner_name": "ExampleMode",
            "member_name": "EXAMPLE_FIRST",
        }
        document[field] = value
        with pytest.raises(ValidationError) as error:
            SourceImportedMemberTypeForm.model_validate(document)
        assert [item["loc"] for item in error.value.errors()] == [(field,)]

    def test_imported_leaf_cannot_conceal_another_argument(self) -> None:
        form = SourceImportedMemberTypeForm(
            kind=SourceTypeKind.IMPORTED_MEMBER, import_index=0, owner_name="ExampleMode", member_name="EXAMPLE_FIRST"
        )
        with pytest.raises(CodeValidationError) as error:
            SourceTypeNode(form=form, children=(SourceTypeNode(form=form, children=()),))
        assert error.value.violation is CodeViolation.INVALID_TYPE_ARITY

    @pytest.mark.parametrize(
        "attack,violation",
        (
            ("out_of_range", CodeViolation.IMPORT_IDENTITY_INDEX_MISMATCH),
            ("missing", CodeViolation.MISSING_TYPE_LIMITATION),
            ("duplicate", CodeViolation.INVALID_TYPE_LIMITATION),
            ("misplaced", CodeViolation.INVALID_TYPE_LIMITATION),
            ("wrong_reason", CodeViolation.INVALID_TYPE_LIMITATION),
            ("wrong_form", CodeViolation.INVALID_TYPE_LIMITATION),
        ),
    )
    def test_map_rejects_forged_evidence_among_valid_siblings(
        self, external_map: CodeMap, attack: str, violation: CodeViolation
    ) -> None:
        document = external_map.model_dump(mode="json")
        source = document["extraction"]["files"]["example_consumer.py"]
        observed = source["declarations"][0]["properties"][0]["type"]
        leaf = observed["root"]["children"][1]
        if attack == "out_of_range":
            leaf["form"]["import_index"] = len(source["imports"])
        elif attack == "missing":
            observed["limitations"].pop()
        elif attack == "duplicate":
            observed["limitations"].append(observed["limitations"][1])
        elif attack == "misplaced":
            observed["limitations"][1]["node_path"] = [2]
        elif attack == "wrong_reason":
            observed["limitations"][1]["reason"] = "unsupported_syntax"
        else:
            leaf["form"] = {"kind": "unsupported"}
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(document)
        assert error.value.violation is violation
        assert CodeMap.model_validate_json(external_map.to_json()) == external_map

    def test_external_members_cannot_be_reported_as_complete_type_coverage(self, external_map: CodeMap) -> None:
        document = external_map.model_dump(mode="json")
        coverage = next(
            item
            for item in document["producer"]["capabilities"]
            if item["capability"] == FactCapability.TYPE_REFERENCES.value
        )
        coverage["status"] = CapabilityStatus.SUPPORTED.value
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(document)
        assert error.value.violation is CodeViolation.UNSUPPORTED_TYPE_WITH_SUPPORTED_CAPABILITY

    def test_copy_cannot_reuse_a_clean_files_validation_after_replacing_a_return_annotation(self) -> None:
        result = self.scan(
            {
                "example_consumer.py": self.source("external/example_consumer"),
                "example_clean.py": self.source("example_clean"),
            }
        )
        files = result.extraction.files
        clean = files[FileId("example_clean.py")]
        (function,) = clean.functions
        changed = function.model_copy(update={"return_type": self.observed(result)})
        copied = clean.model_copy(update={"functions": (changed,)})
        extraction = result.extraction.model_copy(update={"files": {**files, clean.file_id: copied}})
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(result.model_copy(update={"extraction": extraction}))
        assert error.value.violation is CodeViolation.IMPORT_IDENTITY_INDEX_MISMATCH
        assert CodeMap.model_validate_json(result.to_json()) == result

    @pytest.mark.parametrize(
        "provider",
        ("ordinary", "ignored", "duplicate", "rebound", "cycle", "implicit"),
    )
    def test_unproven_export_never_borrows_a_matching_member_from_another_file(self, provider: str) -> None:
        result = self.scan(
            {
                "example_provider.py": self.source(f"providers/{provider}"),
                "example_bridge.py": self.source("example_bridge"),
                "example_decoy.py": self.source("providers/enum"),
                "example_consumer.py": self.source("external/example_consumer"),
            }
        )
        observed = self.observed(result)
        assert [node.form.kind for node in observed.root.children] == [SourceTypeKind.IMPORTED_MEMBER] * 2
        assert [(gap.node_path, gap.reason) for gap in observed.limitations] == [
            ((0,), SourceTypeLimitationKind.UNRESOLVED_MEMBER),
            ((1,), SourceTypeLimitationKind.UNRESOLVED_MEMBER),
        ]

    @pytest.mark.parametrize(
        "binding",
        ("assigned", "conflicting", "shadowed"),
    )
    def test_conflicting_bindings_do_not_authorize_an_import(self, binding: str) -> None:
        result = self.scan(
            {
                "example_provider.py": self.source("providers/enum"),
                "example_other.py": self.source("providers/enum"),
                "example_consumer.py": self.source(f"consumers/{binding}"),
            }
        )
        observed = self.observed(result)
        assert [node.form.kind for node in observed.root.children] == [SourceTypeKind.UNSUPPORTED] * 2
        assert [gap.node_path for gap in observed.limitations] == [(0,), (1,)]

    def test_wildcard_can_shadow_literal_itself_so_dotted_arguments_remain_names(self) -> None:
        result = self.scan(
            {
                "example_provider.py": self.source("providers/enum"),
                "example_consumer.py": self.source("consumers/wildcard"),
            }
        )
        observed = self.observed(result)
        assert [(node.form.kind, node.form.name) for node in observed.root.children] == [
            (SourceTypeKind.NAMED, "ExampleMode.EXAMPLE_FIRST"),
            (SourceTypeKind.NAMED, "ExampleMode.EXAMPLE_LAST"),
        ]

    @pytest.mark.parametrize(
        "change",
        ("replaced", "deleted", "alias_replaced", "alias_deleted"),
    )
    def test_changed_module_attribute_cannot_prove_the_original_enum(self, change: str) -> None:
        result = self.scan(
            {
                "example_provider.py": self.source("providers/enum"),
                "example_other.py": self.source("providers/enum"),
                "example_consumer.py": self.source(f"consumers/{change}"),
            }
        )
        observed = self.observed(result)
        changed, unchanged = observed.root.children
        assert changed.form.kind is SourceTypeKind.UNSUPPORTED
        assert [gap.node_path for gap in observed.limitations] == [(0,)]
        assert unchanged.form == self.member(result, "example_other.py", "EXAMPLE_FIRST")

    def test_external_alias_points_at_the_exact_import_even_with_a_local_namesake(self) -> None:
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

    def test_equal_import_positions_are_local_to_each_file_and_respect_exclusions(self) -> None:
        root = self.project(
            {
                "example_provider.py": self.source("providers/enum"),
                "example_other.py": self.source("providers/enum"),
                "example_consumer.py": self.source("external/example_consumer"),
                "example_second.py": self.source("consumers/second"),
            }
        )
        cache = self.cache_options("example-member-visibility")
        full = self.application.generate_map_cached("python", root, self.scan_policy(), cache)
        policy = self.configured_scan_policy(("example_provider.py",), False)
        limited = self.application.generate_map_cached("python", root, policy, cache)
        assert FileId("example_provider.py") not in limited.extraction.files
        for index, name in enumerate(("EXAMPLE_FIRST", "EXAMPLE_LAST")):
            assert self.observed(full).root.children[index].form == self.member(full, "example_provider.py", name)
            assert self.observed(limited).root.children[index].form == SourceImportedMemberTypeForm(
                kind=SourceTypeKind.IMPORTED_MEMBER, import_index=0, owner_name="ExampleMode", member_name=name
            )
            for result in (full, limited):
                second = result.extraction.files[FileId("example_second.py")].declarations[0].properties[0].type
                assert second.root.children[index].form == self.member(result, "example_other.py", name)
        assert ModwireApplication.create().generate_map_cached("python", root, self.scan_policy(), cache) == full

    def test_provider_only_edits_recover_from_a_failed_scan_and_rebind_unchanged_consumer(self) -> None:
        root = self.project(
            {
                "example_provider.py": self.source("providers/enum"),
                "example_consumer.py": self.source("external/example_consumer"),
            }
        )
        cache = self.cache_options("example-member-provider")
        original = self.application.generate_map_cached("python", root, self.scan_policy(), cache)
        provider = root / "example_provider.py"
        provider.write_text(self.source("providers/broken"), encoding="utf-8")
        with pytest.raises(SourceParseError) as error:
            self.application.generate_map_cached("python", root, self.scan_policy(), cache)
        assert Path(error.value.path).name == provider.name

        provider.write_text(self.source("providers/removed"), encoding="utf-8")
        edited = ModwireApplication.create().generate_map_cached("python", root, self.scan_policy(), cache)
        assert edited == self.application.generate_map("python", root, self.scan_policy())
        first, missing = self.observed(edited).root.children
        assert first.form == self.member(edited, provider.name, "EXAMPLE_FIRST")
        assert first.form != self.member(original, provider.name, "EXAMPLE_FIRST")
        assert missing.form.kind is SourceTypeKind.IMPORTED_MEMBER
        assert [gap.node_path for gap in self.observed(edited).limitations] == [(1,)]

        provider.write_text(self.source("providers/enum"), encoding="utf-8")
        restored = self.application.generate_map_cached("python", root, self.scan_policy(), cache)
        assert self.observed(restored).root.children[1].form == self.member(original, provider.name, "EXAMPLE_LAST")
        warm = ModwireApplication.create().generate_map_cached_with_diagnostics(
            "python", root, self.scan_policy(), cache
        )
        assert warm.outcome(CacheStage.CODE_MAP).hits == 1
        assert CodeMap.model_validate_json(warm.value.to_json()) == restored == original

    def test_nested_aliases_and_reexports_preserve_mixed_positions_and_exact_owners(self) -> None:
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

    def test_relative_import_links_the_same_member_in_each_public_type_slot(self) -> None:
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
