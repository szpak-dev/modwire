import pytest
from pydantic import ValidationError

from modwire.application import (
    CodeMap,
    CodeValidationError,
    CodeViolation,
    ExtractorDescriptor,
    FactCapability,
)

from ..base import TypeEvidenceCase
from ..examples import ExampleMaps


class TestCapabilities(TypeEvidenceCase):
    @pytest.mark.parametrize(
        "section,key",
        (
            ("type_forms", "array"),
            ("type_forms", "no_result"),
            ("callable_parameter_modes", "unspecified"),
            ("tuple_element_modes", "repeated"),
            ("wildcard_bounds", "lower"),
        ),
    )
    def test_even_an_unused_form_or_mode_requires_a_verdict(
        self, native_language: str, examples: ExampleMaps, section: str, key: str
    ) -> None:
        descriptor = examples.scan(native_language).producer.extractor.model_dump(mode="json")
        del descriptor[section][key]
        with pytest.raises(CodeValidationError) as error:
            ExtractorDescriptor.model_validate(descriptor)
        assert error.value.violation is CodeViolation.INCOMPLETE_FACT_CAPABILITIES

    @pytest.mark.parametrize("kind", ("absent", "unsupported"))
    def test_observation_states_are_not_capabilities(
        self, native_language: str, examples: ExampleMaps, kind: str
    ) -> None:
        descriptor = examples.scan(native_language).producer.extractor.model_dump(mode="json")
        descriptor["type_forms"][kind] = "supported"
        with pytest.raises(CodeValidationError) as error:
            ExtractorDescriptor.model_validate(descriptor)
        assert error.value.violation is CodeViolation.INCOMPLETE_FACT_CAPABILITIES

    @pytest.mark.parametrize("field", ("named_type_resolution", "named_type_arguments", "type_forms"))
    def test_legacy_or_incomplete_descriptor_cannot_imply_coverage(
        self, native_language: str, examples: ExampleMaps, field: str
    ) -> None:
        descriptor = examples.scan(native_language).producer.extractor.model_dump(mode="json")
        del descriptor[field]
        with pytest.raises(ValidationError) as error:
            ExtractorDescriptor.model_validate(descriptor)
        assert any(item["loc"] == (field,) and item["type"] == "missing" for item in error.value.errors())

    def test_callable_support_must_agree_with_available_modes(
        self, native_language: str, examples: ExampleMaps
    ) -> None:
        descriptor = examples.scan(native_language).producer.extractor.model_dump(mode="json")
        descriptor["type_forms"]["callable"] = (
            "unsupported" if native_language in ("python", "typescript") else "supported"
        )
        with pytest.raises(CodeValidationError) as error:
            ExtractorDescriptor.model_validate(descriptor)
        assert error.value.violation is CodeViolation.INCOMPLETE_FACT_CAPABILITIES

    @pytest.mark.parametrize("status", ("unsupported", "supported"))
    def test_summary_cannot_override_partial_evidence(
        self, native_language: str, examples: ExampleMaps, status: str
    ) -> None:
        document = examples.scan(native_language).model_dump(mode="json")
        summary = next(
            item
            for item in document["producer"]["capabilities"]
            if item["capability"] == FactCapability.TYPE_REFERENCES
        )
        summary["status"] = status
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(document)
        assert error.value.violation is CodeViolation.INCOMPLETE_FACT_CAPABILITIES
