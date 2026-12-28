import pytest
from pydantic import ValidationError

from modwire.application import (
    CodeValidationError,
    CodeViolation,
    SourceTypeNode,
    SourceTypeObservation,
)

from .base import StructuralPayloadCase


class TestInvalidObservations(StructuralPayloadCase):
    @pytest.mark.parametrize(
        "node",
        (
            {"form": {"kind": "array"}, "children": []},
            {"form": {"kind": "union"}, "children": []},
            {"form": {"kind": "nullable"}, "children": []},
            {"form": {"kind": "unsupported"}, "children": []},
        ),
    )
    def test_invalid_type_tree_rejects_without_poisoning_following_valid_observation(
        self, node: dict[str, object]
    ) -> None:
        with pytest.raises((CodeValidationError, ValidationError)):
            SourceTypeObservation.model_validate({"root": node, "limitations": []})
        valid = {"root": {"form": self.unresolved("ExampleType", "unobserved"), "children": []}, "limitations": []}
        assert SourceTypeObservation.model_validate(valid).model_dump(mode="json") == valid

    @pytest.mark.parametrize("deep", (False, True))
    def test_copied_type_trees_recheck_required_evidence(self, deep: bool) -> None:
        named = SourceTypeNode.model_validate({"form": self.unresolved("Example", "unobserved"), "children": []})
        unsupported = SourceTypeNode.model_validate({"form": {"kind": "unsupported"}, "children": []})
        original = SourceTypeNode.model_validate({"form": {"kind": "array"}, "children": [named]})
        assert SourceTypeObservation(root=original, limitations=()).limitations == ()

        changed = original.model_copy(update={"children": (unsupported,)}, deep=deep)

        with pytest.raises(CodeValidationError) as missing:
            SourceTypeObservation(root=changed, limitations=())
        assert missing.value.violation is CodeViolation.MISSING_TYPE_LIMITATION
        assert SourceTypeObservation(root=original, limitations=()).limitations == ()
        restored = changed.model_copy(update={"children": (named,)}, deep=deep)
        assert SourceTypeObservation(root=restored, limitations=()).limitations == ()

    def test_reused_type_tree_keeps_each_occurrences_limitation_evidence(self) -> None:
        observed = SourceTypeObservation.model_validate(
            {
                "root": {"form": {"kind": "unsupported"}, "children": []},
                "limitations": [
                    {
                        "node_path": [],
                        "reason": "unsupported_syntax",
                        "location": {"kind": "source", "start_line": 1, "end_line": 1},
                        "syntax": {
                            "kind": "observed",
                            "expression": self.fixture_source("type_evidence/edits/example_expression.py").strip(),
                        },
                    }
                ],
            }
        )
        with pytest.raises(CodeValidationError) as missing:
            SourceTypeObservation(root=observed.root, limitations=())
        assert missing.value.violation is CodeViolation.MISSING_TYPE_LIMITATION
        misplaced = observed.limitations[0].model_copy(update={"node_path": (0,)})
        with pytest.raises(CodeValidationError) as invalid:
            SourceTypeObservation(root=observed.root, limitations=(misplaced,))
        assert invalid.value.violation is CodeViolation.INVALID_TYPE_LIMITATION
        assert SourceTypeObservation(root=observed.root, limitations=observed.limitations) == observed
