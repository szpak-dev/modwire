import pytest

from modwire.application import CodeMap, CodeValidationError, CodeViolation, SourceTypeNode

from ..base import TypeEvidenceCase
from ..examples import ExampleMaps


class TestNoResultDocuments(TypeEvidenceCase):
    def test_no_result_leaf_cannot_carry_a_hidden_type(self) -> None:
        child = {"form": {"kind": "absent"}, "children": []}
        with pytest.raises(CodeValidationError) as error:
            SourceTypeNode.model_validate({"form": {"kind": "no_result"}, "children": [child]})
        assert error.value.violation is CodeViolation.INVALID_TYPE_ARITY

    @pytest.mark.parametrize("position", ("argument", "callback_input", "union", "generic"))
    def test_valid_return_cannot_be_reused_in_a_value_position(
        self, native_language: str, examples: ExampleMaps, position: str
    ) -> None:
        if native_language != "typescript":
            examples.assert_return_context(native_language)
            return
        document = examples.scan("typescript").model_dump(mode="json")
        source = document["extraction"]["files"]["example_consumer.ts"]
        functions = {item["name"]: item for item in source["functions"]}
        explicit = functions["example_explicit"]
        result = explicit["return_type"]
        if position == "argument":
            explicit["parameters"][0]["type"] = result
        elif position == "callback_input":
            explicit["parameters"][1]["type"]["root"]["children"][0] = result["root"]
        else:
            functions[f"example_{position}"]["return_type"]["root"]["children"][0] = result["root"]
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(document)
        assert error.value.violation is CodeViolation.INVALID_NO_RESULT_POSITION

    @pytest.mark.parametrize("kind", ("index", "construct"))
    def test_only_call_signatures_accept_no_result(
        self, native_language: str, examples: ExampleMaps, kind: str
    ) -> None:
        if native_language != "typescript":
            examples.assert_return_context(native_language)
            return
        document = examples.scan("typescript").model_dump(mode="json")
        source = document["extraction"]["files"]["example_consumer.ts"]
        signatures = {s["kind"]: s for item in source["declarations"] for s in item["signatures"]}
        signatures[kind]["return_type"] = signatures["call"]["return_type"]
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(document)
        assert error.value.violation is CodeViolation.INVALID_NO_RESULT_POSITION

    def test_property_cannot_claim_its_getters_result(self, native_language: str, examples: ExampleMaps) -> None:
        if native_language != "typescript":
            examples.assert_return_context(native_language)
            return
        document = examples.scan("typescript").model_dump(mode="json")
        source = document["extraction"]["files"]["example_consumer.ts"]
        owner = next(item for item in source["declarations"] if item["name"] == "ExampleAccess")
        owner["properties"][0]["type"] = owner["methods"][0]["return_type"]
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(document)
        assert error.value.violation is CodeViolation.INVALID_NO_RESULT_POSITION
