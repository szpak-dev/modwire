import pytest
from pydantic import ValidationError

from modwire.application import CodeMap, CodeValidationError, CodeViolation, SourceNamedTypeForm

from ..base import TypeEvidenceCase
from ..examples import ExampleMaps


class TestEvidence(TypeEvidenceCase):
    @pytest.mark.parametrize(
        "language,path",
        (
            ("java", ("named_type_resolution",)),
            ("typescript", ("named_type_arguments",)),
            ("python", ("callable_parameter_modes", "ordered")),
            ("python", ("callable_parameter_modes", "unspecified")),
            ("typescript", ("tuple_element_modes", "fixed")),
            ("java", ("wildcard_bounds", "lower")),
            ("java", ("wildcard_bounds", "upper")),
            ("java", ("wildcard_bounds", "unbounded")),
            ("php", ("type_forms", "union")),
            ("python", ("type_forms", "no_result")),
        ),
    )
    def test_evidence_cannot_exceed_declared_support(
        self, examples: ExampleMaps, language: str, path: tuple[str, ...]
    ) -> None:
        document = examples.scan(language).model_dump(mode="json")
        descriptor = document["producer"]["extractor"]
        for key in path[:-1]:
            descriptor = descriptor[key]
        descriptor[path[-1]] = "unsupported"
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(document)
        assert error.value.violation is CodeViolation.OBSERVED_TYPE_WITH_UNSUPPORTED_CAPABILITY

    @pytest.mark.parametrize("attack", ("missing", "unknown", "no_reason", "no_identity"))
    def test_named_leaf_requires_an_explicit_target_state(self, examples: ExampleMaps, attack: str) -> None:
        form = examples.java_field("exampleShort").form.model_dump(mode="json")
        if attack == "missing":
            del form["target"]
        elif attack == "unknown":
            form["target"] = {"kind": "example_unknown"}
        else:
            form["target"] = {"kind": "resolved" if attack == "no_identity" else "unresolved"}
        with pytest.raises(ValidationError) as error:
            SourceNamedTypeForm.model_validate(form)
        assert any(item["loc"][0] == "target" for item in error.value.errors())

    @pytest.mark.parametrize("attack", ("digest", "ordinal", "source", "function"))
    def test_one_forged_nested_target_invalidates_the_map(self, examples: ExampleMaps, attack: str) -> None:
        original = examples.scan("python")
        document = original.model_dump(mode="json")
        consumer = document["extraction"]["files"]["example_consumer.py"]
        function = next(item for item in consumer["functions"] if item["name"] == "example_types")
        target = function["parameters"][0]["type"]["root"]["children"][2]["form"]["target"]
        identity = target["declaration_id"]
        if attack == "digest":
            identity["content_digest"] = "0" * 64
        elif attack == "ordinal":
            identity["ordinal"] += 1
        elif attack == "source":
            identity["source_id"] = "example_missing.py"
        else:
            target["declaration_id"] = function["declaration_id"]
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(document)
        assert error.value.violation is CodeViolation.UNKNOWN_DECLARATION_TARGET

    def test_relation_cannot_disagree_with_its_type_target(self, examples: ExampleMaps) -> None:
        document = examples.scan("ruby").model_dump(mode="json")
        source = document["extraction"]["files"]["example_consumer.rb"]
        relation = source["declaration_relations"][0]
        relation["target_type"]["root"]["form"]["target"] = {"kind": "unresolved", "reason": "external"}
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(document)
        assert error.value.violation is CodeViolation.UNKNOWN_DECLARATION_TARGET
