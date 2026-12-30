import json
import shutil
from pathlib import Path

import pytest
from pydantic import ValidationError

from modwire.application import (
    CacheStage,
    CodeMap,
    CodeValidationError,
    CodeViolation,
    FileId,
    InventoryStatus,
    ModwireApplication,
    SourceDeclaration,
    SourceMemberRelationKind,
    SourcePropertyPayloadKind,
)

from ..base_test import ApplicationTestCase


class TestEnumCandidateBoundaries(ApplicationTestCase):
    @pytest.fixture(scope="module")
    def candidate_root(self, tmp_path_factory: pytest.TempPathFactory) -> Path:
        root = tmp_path_factory.mktemp("example-candidates")
        source = ApplicationTestCase.repository / "tests/fixtures/computed_properties/python/enum_members.py"
        shutil.copyfile(source, root / "example.py")
        return root

    def owner(self, code_map: CodeMap, name: str) -> SourceDeclaration:
        return next(item for item in code_map.extraction.files[FileId("example.py")].declarations if item.name == name)

    @pytest.mark.parametrize("candidate_name", ("example_sync", "ExampleNested"))
    @pytest.mark.parametrize("attack", ("missing_source", "foreign_capture", "wrong_owner", "out_of_bounds"))
    def test_candidate_identity_owner_and_location_cannot_be_forged(
        self, candidate_control: CodeMap, candidate_name: str, attack: str
    ) -> None:
        if candidate_control.producer.extractor.language != "python":
            self.assert_no_candidate_evidence(candidate_control)
            return
        original = candidate_control
        source = original.extraction.files[FileId("example.py")]
        candidate = next(
            item
            for item in source.member_relations
            if item.source_declaration_id.qualified_name == f"ExampleValues.{candidate_name}"
        )
        forged = candidate.model_dump(mode="json")
        if attack == "missing_source":
            forged["source_declaration_id"]["qualified_name"] = "ExampleMissing"
        elif attack == "foreign_capture":
            forged["source_declaration_id"]["content_digest"] = "0" * 64
        elif attack == "wrong_owner":
            forged["owner_declaration_id"] = self.owner(original, "ExampleOrdinary").model_dump(mode="json")[
                "declaration_id"
            ]
        else:
            forged["source_location"] = {
                "kind": "source",
                "start_line": source.line_count + 1,
                "end_line": source.line_count + 1,
            }
        serialized = original.model_dump_json().replace(candidate.model_dump_json(), json.dumps(forged), 1)
        with pytest.raises(CodeValidationError) as raised:
            CodeMap.model_validate_json(serialized)
        assert raised.value.violation is CodeViolation.INVALID_MEMBER_RELATION
        assert CodeMap.model_validate_json(original.to_json()) == original

    @pytest.mark.parametrize("field", ("owner_declaration_id", "source_location", "reason"))
    def test_candidate_contract_requires_explicit_evidence(self, candidate_control: CodeMap, field: str) -> None:
        if candidate_control.producer.extractor.language != "python":
            self.assert_no_candidate_evidence(candidate_control)
            return
        original = candidate_control
        candidate = original.extraction.files[FileId("example.py")].member_relations[0]
        forged = candidate.model_dump(mode="json")
        del forged[field]
        with pytest.raises(ValidationError) as raised:
            CodeMap.model_validate_json(
                original.model_dump_json().replace(candidate.model_dump_json(), json.dumps(forged), 1)
            )
        assert any(error["type"] == "missing" and error["loc"][-1] == field for error in raised.value.errors())

    @pytest.mark.parametrize("attack", ("complete", "missing_nested", "mislocated_nested"))
    def test_nested_candidate_requires_its_own_local_incomplete_coverage(
        self, candidate_control: CodeMap, attack: str
    ) -> None:
        if candidate_control.producer.extractor.language != "python":
            self.assert_no_candidate_evidence(candidate_control)
            return
        original = candidate_control
        owner = self.owner(original, "ExampleValues")
        coverage = owner.inventory.properties
        candidate = next(
            item
            for item in original.extraction.files[FileId("example.py")].member_relations
            if item.source_declaration_id.qualified_name == "ExampleValues.ExampleNested"
        )
        forged = coverage.model_dump(mode="json")
        if attack == "complete":
            forged = {"status": "complete", "limitations": []}
        elif attack == "missing_nested":
            forged["limitations"] = [
                item
                for item in forged["limitations"]
                if item["location"] != candidate.source_location.model_dump(mode="json")
            ]
        else:
            for item in forged["limitations"]:
                if item["location"] == candidate.source_location.model_dump(mode="json"):
                    item["location"] = {"kind": "source", "start_line": 1, "end_line": 1}
        with pytest.raises(CodeValidationError) as raised:
            CodeMap.model_validate_json(
                original.model_dump_json().replace(coverage.model_dump_json(), json.dumps(forged), 1)
            )
        assert raised.value.violation is (
            CodeViolation.INVALID_INVENTORY_STATE
            if attack == "complete"
            else CodeViolation.INVALID_INVENTORY_SOURCE_RANGE
        )

    @pytest.mark.parametrize("variant, mutated", (("unchanged", False), ("cleared", True), ("reassigned", True)))
    def test_only_proven_ignore_exclusions_suppress_nested_candidates(
        self, candidate_control: CodeMap, variant: str, mutated: bool
    ) -> None:
        if candidate_control.producer.extractor.language != "python":
            self.assert_no_candidate_evidence(candidate_control)
            return
        self.write_files(self.fixture_files(f"behavioral/application/20_enum_candidates/{variant}"))
        result = self.application.generate_map("python", str(self.workspace), self.scan_policy())
        owner = self.owner(result, "ExampleValues")
        candidates = result.extraction.files[FileId("example.py")].member_relations
        assert len(candidates) == (1 if mutated else 0)
        assert owner.inventory.properties.status is (
            InventoryStatus.INCOMPLETE if mutated else InventoryStatus.COMPLETE
        )
        assert CodeMap.model_validate_json(result.to_json()) == result

    def test_enum_candidates_preserve_authored_members_siblings_and_ordinary_controls(
        self, candidate_control: CodeMap
    ) -> None:
        if candidate_control.producer.extractor.language != "python":
            self.assert_no_candidate_evidence(candidate_control)
            return
        result = candidate_control
        owner = self.owner(result, "ExampleValues")
        source = result.extraction.files[FileId("example.py")]
        assert {item.name for item in owner.methods} == {"example_sync", "example_async"}
        assert {item.name for item in owner.properties} == {"EXAMPLE_SIBLING", "_ignore_"}
        assert (
            next(item for item in owner.properties if item.name == "EXAMPLE_SIBLING").payload.kind
            is SourcePropertyPayloadKind.ENUM_MEMBER
        )
        assert (
            next(item for item in owner.properties if item.name == "_ignore_").payload.kind
            is SourcePropertyPayloadKind.ORDINARY
        )
        assert {item.source_declaration_id.qualified_name for item in source.member_relations} == {
            "ExampleValues.example_sync",
            "ExampleValues.example_async",
            "ExampleValues.ExampleNested",
            "ExampleValues.ExampleImplicit",
            "ExampleValues.ExampleWrapped",
        }
        assert all(
            item.kind is SourceMemberRelationKind.PROPERTY_CANDIDATE
            and item.owner_declaration_id == owner.declaration_id
            for item in source.member_relations
        )
        assert {item.source_location for item in source.member_relations} == {
            item.location for item in owner.inventory.properties.limitations
        }
        assert owner.inventory.properties.status is InventoryStatus.INCOMPLETE
        for name in ("ExampleOrdinary", "ExampleEmpty"):
            assert self.owner(result, name).inventory.properties.status is InventoryStatus.COMPLETE
        assert {item.name for item in source.declarations} >= {"ExampleExcluded", "ExampleIgnored", "ExampleNested"}

    def test_json_reopened_cache_and_manifest_preserve_candidate_contract(
        self, native_language: str, candidate_root: Path
    ) -> None:
        if native_language != "python":
            candidate_root = self.repository / "tests/fixtures/tuple_enum" / native_language
        expected = self.application.generate_map(native_language, candidate_root, self.scan_policy())
        cache = self.cache_options("example-enum-candidates")
        cold = self.application.generate_map_cached_with_diagnostics(
            native_language, candidate_root, self.scan_policy(), cache
        )
        warm = ModwireApplication.create().generate_map_cached_with_diagnostics(
            native_language, candidate_root, self.scan_policy(), cache
        )
        assert cold.value == warm.value == expected
        assert warm.outcome(CacheStage.CODE_MAP).hits == 1
        assert warm.outcome(CacheStage.CODE_MAP).computed == 0
        assert CodeMap.model_validate_json(expected.to_json()) == expected
        manifest = self.application.read_implementation_manifest(
            self.application.implementation_manifest(expected, self.application.implementation_manifest_formats()[0])
        )
        relations = {item for source in expected.extraction.files.values() for item in source.member_relations}
        assert set(manifest.member_relations) == relations
        candidates = [item for item in relations if item.kind is SourceMemberRelationKind.PROPERTY_CANDIDATE]
        if native_language == "python":
            assert len(candidates) == 5
            assert expected.producer.extractor.version == "15"
        else:
            assert not candidates
            fields = [
                prop
                for source in expected.extraction.files.values()
                for owner in source.declarations
                for prop in owner.properties
            ]
            assert fields
            assert any(item.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER for item in fields) == (
                native_language != "ruby"
            )
        assert expected.schema_version == 22
        assert manifest.schema_version == 14

    @pytest.fixture(scope="module")
    def candidate_control(self, native_language: str, candidate_root: Path) -> CodeMap:
        if native_language == "python":
            return self.application.generate_map(native_language, candidate_root, self.scan_policy())
        root = self.repository / "tests/fixtures/tuple_enum" / native_language
        return self.application.generate_map(native_language, root, self.scan_policy())

    def assert_no_candidate_evidence(self, result: CodeMap) -> None:
        (source,) = result.extraction.files.values()
        assert not any(item.kind is SourceMemberRelationKind.PROPERTY_CANDIDATE for item in source.member_relations)
        assert source.declarations
        for owner in source.declarations:
            assert owner.inventory.properties.status is InventoryStatus.COMPLETE
        ordinary = next(item for item in source.declarations if item.name.split(".")[-1] == "ExampleOrdinary")
        assert all(item.payload.kind is SourcePropertyPayloadKind.ORDINARY for item in ordinary.properties)
        assert any(
            item.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
            for owner in source.declarations
            for item in owner.properties
        ) == (result.producer.extractor.language != "ruby")
