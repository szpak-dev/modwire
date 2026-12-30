import pytest

from modwire.application import (
    CapabilityStatus,
    CodeMap,
    CodeValidationError,
    CodeViolation,
    SourceTypeKind,
    SourceTypeNode,
)

from ..base import TypeEvidenceCase
from ..examples import ExampleMaps


class TestNoResultDocuments(TypeEvidenceCase):
    def test_no_result_leaf_cannot_carry_a_hidden_type(self) -> None:
        child = {"form": {"kind": "absent"}, "children": []}
        with pytest.raises(CodeValidationError) as error:
            SourceTypeNode.model_validate({"form": {"kind": "no_result"}, "children": [child]})
        assert error.value.violation is CodeViolation.INVALID_TYPE_ARITY

    @pytest.mark.parametrize(
        ("language", "position"),
        (
            *(
                (language, position)
                for language in ("python", "typescript", "php", "java")
                for position in ("argument", "callback_input", "union", "generic")
            ),
            ("ruby", "unsupported"),
        ),
    )
    def test_valid_return_cannot_be_reused_in_a_value_position(
        self, language: str, examples: ExampleMaps, position: str
    ) -> None:
        original = examples.scan(language)
        examples.assert_return_context(language)
        document = original.model_dump(mode="json")
        source = document["extraction"]["files"][examples.consumer(language).file_id]
        if language == "ruby":
            assert original.producer.extractor.type_forms[SourceTypeKind.NO_RESULT] is CapabilityStatus.UNSUPPORTED
            assert all(
                item.type.root.form.kind is SourceTypeKind.ABSENT
                for function in examples.consumer(language).canonical_callables()
                for item in function.parameters
            )
            owner = next(item for item in source["declarations"] if item["name"] == "ExampleConsumer")
            method = next(item for item in owner["methods"] if item["name"] == "example_void")
            method["return_type"]["root"]["form"] = {"kind": "no_result"}
            with pytest.raises(CodeValidationError) as unsupported:
                CodeMap.model_validate(document)
            assert unsupported.value.violation is CodeViolation.OBSERVED_TYPE_WITH_UNSUPPORTED_CAPABILITY
            assert CodeMap.model_validate_json(original.to_json()) == original
            return
        if language == "java":
            owner = source["declarations"][0]
            methods = {method["name"]: method for method in owner["methods"]}
            result = methods["example_explicit"]["return_type"]
            if position == "argument":
                methods["exampleShadow"]["parameters"][0]["type"] = result
            elif position == "generic":
                owner["properties"][0]["type"]["root"]["children"][0] = result["root"]
            else:
                if position == "callback_input":
                    assert (
                        original.producer.extractor.type_forms[SourceTypeKind.CALLABLE] is CapabilityStatus.UNSUPPORTED
                    )
                else:
                    assert original.producer.extractor.type_forms[SourceTypeKind.UNION] is CapabilityStatus.PARTIAL
                    assert not any(
                        SourceTypeKind.UNION in original.type_kinds(field.type)
                        for field in examples.consumer(language).declarations[0].properties
                    )
                return
        else:
            functions = {item["name"]: item for item in source["functions"]}
            explicit = functions["example_explicit"]
            result = explicit["return_type"]
            if language == "php":
                parameters = functions["example_types"]["parameters"]
                if position == "argument":
                    parameters[0]["type"] = result
                elif position == "union":
                    parameters[2]["type"]["root"]["children"][0] = result["root"]
                else:
                    if position == "callback_input":
                        assert (
                            original.producer.extractor.type_forms[SourceTypeKind.CALLABLE]
                            is CapabilityStatus.UNSUPPORTED
                        )
                    else:
                        assert original.producer.extractor.named_type_arguments is CapabilityStatus.UNSUPPORTED
                    return
            elif position == "argument":
                explicit["parameters"][0]["type"] = result
            elif position == "callback_input":
                explicit["parameters"][1]["type"]["root"]["children"][0] = result["root"]
            else:
                name = "example_types" if language == "python" and position == "generic" else f"example_{position}"
                functions[name]["return_type"]["root"]["children"][0] = result["root"]
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(document)
        assert error.value.violation is CodeViolation.INVALID_NO_RESULT_POSITION
        assert CodeMap.model_validate_json(original.to_json()) == original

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
