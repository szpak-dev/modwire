import pytest

from modwire.application import CodeValidationError, CodeViolation, SourceTypeObservation

from ..base import TypeEvidenceCase
from ..examples import ExampleMaps


class TestLimitations(TypeEvidenceCase):
    @pytest.mark.parametrize("path", ((), (2,), (0, 0), (0,)))
    def test_signature_gap_must_address_a_single_named_leaf_once(
        self, native_language: str, examples: ExampleMaps, path: tuple[int, ...]
    ) -> None:
        if native_language != "php":
            examples.assert_parameter_signatures(native_language)
            return
        slot = examples.php_parameter(2)
        (gap,) = slot.limitations
        changed = gap.model_copy(update={"node_path": path})
        with pytest.raises(CodeValidationError) as error:
            SourceTypeObservation(root=slot.root, limitations=(gap, changed))
        assert error.value.violation is CodeViolation.INVALID_TYPE_LIMITATION

    def test_generic_arguments_cannot_hide_behind_an_unavailable_signature(
        self, native_language: str, examples: ExampleMaps
    ) -> None:
        if native_language != "php":
            examples.assert_parameter_signatures(native_language)
            return
        slot = examples.php_parameter(0)
        with pytest.raises(CodeValidationError) as error:
            SourceTypeObservation(root=examples.java_field("exampleShort"), limitations=slot.limitations)
        assert error.value.violation is CodeViolation.INVALID_TYPE_LIMITATION
