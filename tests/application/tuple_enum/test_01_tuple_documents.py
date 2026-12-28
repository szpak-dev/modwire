import pytest
from pydantic import ValidationError

from modwire.application import (
    CodeValidationError,
    CodeViolation,
    SourceTypeObservation,
)

from .base import TupleEnumCase


class TestTupleDocuments(TupleEnumCase):
    @pytest.mark.parametrize(
        "form",
        (
            {"kind": "tuple"},
            {"kind": "tuple", "element_mode": "example_unknown"},
            {"kind": "tuple", "element_mode": None},
            {"kind": "tuple", "element_mode": True},
            {"kind": "tuple", "element_mode": "fixed", "example_extra": 1},
        ),
    )
    def test_public_type_document_rejects_missing_or_invalid_tuple_mode(self, form: dict[str, object]) -> None:
        with pytest.raises(ValidationError):
            SourceTypeObservation.model_validate({"root": {"form": form, "children": []}, "limitations": []})

    @pytest.mark.parametrize("count", (0, 2, 3))
    def test_public_type_document_rejects_repeated_tuple_without_exactly_one_child(self, count: int) -> None:
        element = {"kind": "named", "name": "Example", "target": {"kind": "unresolved", "reason": "unobserved"}}
        with pytest.raises(CodeValidationError) as raised:
            SourceTypeObservation.model_validate(
                {
                    "root": {
                        "form": {"kind": "tuple", "element_mode": "repeated"},
                        "children": [{"form": element, "children": []}] * count,
                    },
                    "limitations": [],
                }
            )
        assert raised.value.violation is CodeViolation.INVALID_TYPE_ARITY
