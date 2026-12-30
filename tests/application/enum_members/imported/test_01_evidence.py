import pytest
from pydantic import ValidationError

from modwire.application import (
    CapabilityStatus,
    CodeMap,
    CodeValidationError,
    CodeViolation,
    FactCapability,
    FileId,
    SourceImportedMemberTypeForm,
    SourceTypeKind,
    SourceTypeNode,
)

from .base import ImportedMemberCase


class TestEvidence(ImportedMemberCase):
    @pytest.mark.parametrize(
        "field,value",
        (
            ("import_index", -1),
            ("import_index", True),
            ("import_index", "0"),
            ("import_index", 0.0),
            ("owner_name", ""),
            ("member_name", ""),
        ),
    )
    def test_external_reference_rejects_malformed_evidence(self, field: str, value: object) -> None:
        document: dict[str, object] = {
            "kind": "imported_member",
            "import_index": 0,
            "owner_name": "ExampleMode",
            "member_name": "EXAMPLE_FIRST",
        }
        document[field] = value
        with pytest.raises(ValidationError) as error:
            SourceImportedMemberTypeForm.model_validate(document)
        assert [item["loc"] for item in error.value.errors()] == [(field,)]

    def test_imported_leaf_cannot_conceal_another_argument(self) -> None:
        form = SourceImportedMemberTypeForm(
            kind=SourceTypeKind.IMPORTED_MEMBER, import_index=0, owner_name="ExampleMode", member_name="EXAMPLE_FIRST"
        )
        with pytest.raises(CodeValidationError) as error:
            SourceTypeNode(form=form, children=(SourceTypeNode(form=form, children=()),))
        assert error.value.violation is CodeViolation.INVALID_TYPE_ARITY

    @pytest.mark.parametrize(
        "attack,violation",
        (
            ("out_of_range", CodeViolation.IMPORT_IDENTITY_INDEX_MISMATCH),
            ("missing", CodeViolation.MISSING_TYPE_LIMITATION),
            ("duplicate", CodeViolation.INVALID_TYPE_LIMITATION),
            ("misplaced", CodeViolation.INVALID_TYPE_LIMITATION),
            ("wrong_reason", CodeViolation.INVALID_TYPE_LIMITATION),
            ("wrong_form", CodeViolation.INVALID_TYPE_LIMITATION),
        ),
    )
    def test_map_rejects_forged_evidence_among_valid_siblings(
        self, imported_control: CodeMap, attack: str, violation: CodeViolation
    ) -> None:
        if imported_control.producer.extractor.language != "python":
            self.assert_no_imported_evidence(imported_control)
            return
        document = imported_control.model_dump(mode="json")
        source = document["extraction"]["files"]["example_consumer.py"]
        observed = source["declarations"][0]["properties"][0]["type"]
        leaf = observed["root"]["children"][1]
        if attack == "out_of_range":
            leaf["form"]["import_index"] = len(source["imports"])
        elif attack == "missing":
            observed["limitations"].pop()
        elif attack == "duplicate":
            observed["limitations"].append(observed["limitations"][1])
        elif attack == "misplaced":
            observed["limitations"][1]["node_path"] = [2]
        elif attack == "wrong_reason":
            observed["limitations"][1]["reason"] = "unsupported_syntax"
        else:
            leaf["form"] = {"kind": "unsupported"}
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(document)
        assert error.value.violation is violation
        assert CodeMap.model_validate_json(imported_control.to_json()) == imported_control

    def test_external_members_cannot_be_reported_as_complete_type_coverage(self, imported_control: CodeMap) -> None:
        if imported_control.producer.extractor.language != "python":
            self.assert_no_imported_evidence(imported_control)
            return
        document = imported_control.model_dump(mode="json")
        coverage = next(
            item
            for item in document["producer"]["capabilities"]
            if item["capability"] == FactCapability.TYPE_REFERENCES.value
        )
        descriptor = document["producer"]["extractor"]
        for field in ("type_forms", "callable_parameter_modes", "tuple_element_modes", "wildcard_bounds"):
            descriptor[field] = dict.fromkeys(descriptor[field], CapabilityStatus.SUPPORTED.value)
        descriptor["named_type_arguments"] = descriptor["named_type_resolution"] = CapabilityStatus.SUPPORTED.value
        coverage["status"] = CapabilityStatus.SUPPORTED.value
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(document)
        assert error.value.violation is CodeViolation.UNSUPPORTED_TYPE_WITH_SUPPORTED_CAPABILITY

    def test_copy_cannot_reuse_a_clean_files_validation_after_replacing_a_return_annotation(
        self, imported_control: CodeMap
    ) -> None:
        if imported_control.producer.extractor.language != "python":
            self.assert_no_imported_evidence(imported_control)
            return
        result = self.scan(
            {
                "example_consumer.py": self.source("external/example_consumer"),
                "example_clean.py": self.source("example_clean"),
            }
        )
        files = result.extraction.files
        clean = files[FileId("example_clean.py")]
        (function,) = clean.functions
        changed = function.model_copy(update={"return_type": self.observed(result)})
        copied = clean.model_copy(update={"functions": (changed,)})
        extraction = result.extraction.model_copy(update={"files": {**files, clean.file_id: copied}})
        with pytest.raises(CodeValidationError) as error:
            CodeMap.model_validate(result.model_copy(update={"extraction": extraction}))
        assert error.value.violation is CodeViolation.IMPORT_IDENTITY_INDEX_MISMATCH
        assert CodeMap.model_validate_json(result.to_json()) == result
