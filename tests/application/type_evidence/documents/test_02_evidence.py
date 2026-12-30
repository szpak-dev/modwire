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
            ("ruby", ("named_type_resolution",)),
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
    def test_named_leaf_requires_an_explicit_target_state(
        self, native_language: str, examples: ExampleMaps, attack: str
    ) -> None:
        form = examples.reference(native_language).form.model_dump(mode="json")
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
    def test_one_forged_nested_target_invalidates_the_map(
        self, native_language: str, examples: ExampleMaps, attack: str
    ) -> None:
        original = examples.scan(native_language)
        document = original.model_dump(mode="json")
        consumer = document["extraction"]["files"][examples.consumer(native_language).file_id]
        if native_language == "java":
            target = consumer["declarations"][0]["properties"][0]["type"]["root"]["form"]["target"]
        elif native_language == "ruby":
            target = consumer["declaration_relations"][0]["target_type"]["root"]["form"]["target"]
        else:
            function = next(item for item in consumer["functions"] if item["name"] == "example_types")
            if native_language == "php":
                target = function["parameters"][2]["type"]["root"]["children"][1]["form"]["target"]
            else:
                target = function["parameters"][0]["type"]["root"]["children"][2]["form"]["target"]
        identity = target["declaration_id"]
        if attack == "digest":
            identity["content_digest"] = "0" * 64
        elif attack == "ordinal":
            identity["ordinal"] += 1
        elif attack == "source":
            identity["source_id"] = "example_missing.py"
        else:
            target["declaration_id"] = (consumer["functions"] or consumer["declarations"][-1]["methods"])[0][
                "declaration_id"
            ]
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(document)
        assert error.value.violation is CodeViolation.UNKNOWN_DECLARATION_TARGET

    def test_relation_cannot_disagree_with_its_type_target(self, native_language: str, examples: ExampleMaps) -> None:
        group = "type_relations" if native_language in ("python", "typescript") else "structural_fidelity"
        root = self.repository / "tests/fixtures" / group / native_language
        result = (
            examples.scan("ruby")
            if native_language == "ruby"
            else self.application.generate_map(native_language, root, self.scan_policy())
        )
        document = result.model_dump(mode="json")
        relations = [r for source in document["extraction"]["files"].values() for r in source["declaration_relations"]]
        relation = next(r for r in relations if r["target"]["kind"] == "resolved")
        relation["target_type"]["root"]["form"]["target"] = {"kind": "unresolved", "reason": "external"}
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(document)
        assert error.value.violation is CodeViolation.UNKNOWN_DECLARATION_TARGET
