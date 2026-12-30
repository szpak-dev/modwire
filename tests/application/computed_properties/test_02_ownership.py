import json

import pytest
from pydantic import ValidationError

from modwire.application import (
    CodeMap,
    CodeValidationError,
    CodeViolation,
    FileId,
    InventoryStatus,
    SourceMemberRelationKind,
    SourceResolvedTarget,
)

from .base import ComputedPropertyCase


class TestOwnership(ComputedPropertyCase):
    @pytest.fixture(scope="module")
    def accessor_map(self, native_language: str) -> CodeMap:
        return self.example_map(native_language)

    @pytest.mark.parametrize(
        "original,forged",
        (
            ("property_candidate", "getter_of"),
            ("property_candidate", "setter_of"),
            ("getter_of", "property_candidate"),
            ("setter_of", "property_candidate"),
        ),
    )
    def test_public_map_rejects_a_relation_kind_incompatible_with_its_payload(
        self, accessor_map: CodeMap, native_language: str, original: str, forged: str
    ) -> None:
        payload = json.loads(accessor_map.to_json())
        (source,) = payload["extraction"]["files"].values()
        relations = source["member_relations"]
        kinds = {
            "python": {"getter_of", "setter_of", "property_candidate"},
            "typescript": {"getter_of", "setter_of"},
            "java": set(),
            "ruby": set(),
            "php": set(),
        }[native_language]
        assert {item["kind"] for item in relations} == kinds
        if original not in kinds:
            expected = "incomplete" if native_language == "php" else "complete"
            assert source["inventory"]["member_relations"]["status"] == expected
            assert CodeMap.model_validate_json(json.dumps(payload)) == accessor_map
            return
        relation = next(item for item in relations if item["kind"] == original)
        relation["kind"] = forged
        with pytest.raises(ValidationError):
            CodeMap.model_validate_json(json.dumps(payload))

    @pytest.mark.parametrize("relation_kind", ("property_candidate", "getter_of", "setter_of"))
    @pytest.mark.parametrize("attack", ("complete", "mislocated", "scope_only"))
    def test_public_map_rejects_erased_or_unrelated_completeness_evidence(
        self, native_properties: CodeMap, property_map: CodeMap, relation_kind: str, attack: str
    ) -> None:
        if native_properties.producer.extractor.language != "python":
            self.assert_native_accessors(native_properties)
            return
        original = property_map
        coverage = self.owner(original, "ExampleProperties").inventory.properties
        candidate = next(
            item
            for source in original.extraction.files.values()
            for item in source.member_relations
            if item.kind is SourceMemberRelationKind.PROPERTY_CANDIDATE
        )
        serialized = original.model_dump_json()
        if relation_kind != "property_candidate":
            accessor = {
                "kind": relation_kind,
                "source_declaration_id": candidate.model_dump(mode="json")["source_declaration_id"],
                "target": {"kind": "unresolved", "reason": candidate.reason.value},
            }
            serialized = serialized.replace(candidate.model_dump_json(), json.dumps(accessor), 1)
        assert CodeMap.model_validate_json(serialized)
        marker = coverage.model_dump_json()
        assert marker in serialized
        if attack == "complete":
            replacement = '{"status":"complete","limitations":[]}'
        elif attack == "mislocated":
            location = coverage.limitations[0].location
            replacement = marker.replace(location.model_dump_json(), '{"kind":"source","start_line":1,"end_line":1}')
        else:
            location = coverage.limitations[0].location
            replacement = marker.replace(location.model_dump_json(), '{"kind":"scope"}')
        with pytest.raises(CodeValidationError):
            CodeMap.model_validate_json(serialized.replace(marker, replacement, 1))
        assert CodeMap.model_validate_json(original.model_dump_json()) == original

    def test_public_map_rejects_resolved_property_candidate(
        self, native_properties: CodeMap, property_map: CodeMap
    ) -> None:
        if native_properties.producer.extractor.language != "python":
            self.assert_native_accessors(native_properties)
            return
        original = property_map
        source = original.extraction.files[FileId("src/example.py")]
        candidate = next(
            item for item in source.member_relations if item.kind is SourceMemberRelationKind.PROPERTY_CANDIDATE
        )
        forged = candidate.model_dump(mode="json")
        forged["target"] = SourceResolvedTarget(
            declaration_id=source.declarations[0].properties[0].declaration_id
        ).model_dump(mode="json")
        serialized = original.model_dump_json()
        assert candidate.model_dump_json() in serialized
        with pytest.raises(ValidationError) as raised:
            CodeMap.model_validate_json(serialized.replace(candidate.model_dump_json(), json.dumps(forged), 1))
        assert any(
            error["type"] == "extra_forbidden" and error["loc"][-1] == "target" for error in raised.value.errors()
        )

    @pytest.mark.parametrize("attack", ("missing_member", "foreign_owner"))
    def test_partial_limitations_cannot_hide_other_unresolved_members(
        self, native_properties: CodeMap, attack: str
    ) -> None:
        if native_properties.producer.extractor.language != "python":
            self.assert_native_accessors(native_properties)
            return
        self.copy_python_scenario("multiple_owners.py")
        original = self.application.generate_map("python", str(self.workspace), self.scan_policy())
        first = self.owner(original, "ExampleFirst").inventory.properties
        second = self.owner(original, "ExampleSecond").inventory.properties
        assert len(first.limitations) == 2
        assert len(second.limitations) == 1
        replacement = first.model_copy(
            update={"limitations": first.limitations[1:] if attack == "missing_member" else second.limitations}
        )
        serialized = original.model_dump_json()
        assert first.model_dump_json() in serialized
        with pytest.raises(CodeValidationError) as raised:
            CodeMap.model_validate_json(serialized.replace(first.model_dump_json(), replacement.model_dump_json(), 1))
        assert raised.value.violation is CodeViolation.INVALID_INVENTORY_SOURCE_RANGE
        assert self.owner(original, "ExampleEmpty").inventory.properties.status is InventoryStatus.COMPLETE
        assert CodeMap.model_validate_json(original.to_json()) == original

    def test_public_map_rejects_accessor_target_from_another_owner(self, native_properties: CodeMap) -> None:
        language = native_properties.language
        if language not in ("python", "typescript"):
            self.assert_native_accessors(native_properties)
            return
        suffix = "py" if language == "python" else "ts"
        self.write_files({f"example.{suffix}": self.fixture_source(f"computed_properties/{language}/owners.{suffix}")})
        original = self.application.generate_map(language, str(self.workspace), self.scan_policy())
        (source,) = original.extraction.files.values()
        assert len(source.member_relations) == 2
        relation = source.member_relations[0]
        assert relation.target.declaration_id == self.owner(original, "ExampleFirst").properties[0].declaration_id
        other = self.owner(original, "ExampleSecond").properties[0]
        forged = relation.model_copy(update={"target": SourceResolvedTarget(declaration_id=other.declaration_id)})
        serialized = original.model_dump_json()
        assert relation.model_dump_json() in serialized
        with pytest.raises(CodeValidationError) as raised:
            CodeMap.model_validate_json(serialized.replace(relation.model_dump_json(), forged.model_dump_json(), 1))
        assert raised.value.violation is CodeViolation.INVALID_MEMBER_RELATION
        assert CodeMap.model_validate_json(serialized) == original
