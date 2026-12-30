import hashlib
import json
import os
import sys
from collections.abc import Callable
from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError

from modwire.application import (
    ArchitectureConfigError,
    ArchitectureConfigValidationError,
    ArchitectureConfigViolation,
    ArchitectureError,
    ArchitectureShapeError,
    ArchitectureShapeValidationError,
    CacheAccessError,
    CacheError,
    CacheOwnershipError,
    CacheValidationError,
    CodeError,
    CodeValidationError,
    ConfigurationLoadError,
    DigestAlgorithm,
    DuplicateIdentityError,
    ExtractionError,
    ExtractorContractError,
    ExtractorContractViolation,
    ExtractorError,
    ExtractorExecutionError,
    ExtractorResourceError,
    ExtractorUnavailableError,
    ImplementationManifestDocument,
    ImplementationManifestError,
    ImplementationManifestValidationError,
    InitializationError,
    InvalidImplementationManifestError,
    InvalidInitializationTargetError,
    InvalidSourceRootError,
    ManifestFormat,
    ModwireError,
    PipelineError,
    PipelineValidationError,
    PipelineViolation,
    SourceAccessError,
    SourceCall,
    SourceObservationInvalidatedError,
    SourceParseError,
    UnknownFlowAnalyzerError,
    UnsupportedLanguageError,
    UnsupportedManifestFormatError,
    UnsupportedParserError,
)

from ..support.native_source import NativeSource
from .base_test import ApplicationTestCase


class TestModwireApplicationAttacks(ApplicationTestCase):
    @pytest.fixture(scope="module")
    def call_manifest_document(self, native_language: str) -> ImplementationManifestDocument:
        language = native_language
        root = self.repository / "tests/fixtures/implementation_manifest" / language / "calls"
        format = self.application.implementation_manifest_formats()[0]
        return self.application.implementation_manifest(
            self.application.generate_map(language, root, self.scan_policy()), format
        )

    @pytest.fixture(scope="module")
    def canonical_manifest(self, native_language: str) -> ImplementationManifestDocument:
        root = self.repository / "tests/fixtures/implementation_manifest" / native_language / "canonical"
        return self.application.implementation_manifest(
            self.application.generate_map(native_language, root, self.scan_policy()),
            self.application.implementation_manifest_formats()[0],
        )

    def tampered_document(
        self,
        document: ImplementationManifestDocument,
        mutate: Callable[[dict[str, Any]], None],
    ) -> ImplementationManifestDocument:
        payload = json.loads(document.payload)
        mutate(payload)
        serialized = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        return document.model_copy(
            update={
                "payload": serialized,
                "digest": hashlib.sha256(serialized.encode("utf-8")).hexdigest(),
            }
        )

    def repeat_identity_with_different_evidence(self, payload: dict[str, Any]) -> None:
        repeated = {**payload["calls"][0], "line": payload["calls"][0]["line"] + 1}
        payload["calls"].append(repeated)

    def remove_relationship_evidence(self, payload: dict[str, Any]) -> None:
        member = next(
            coverage for coverage in payload["producer"]["relationship_capabilities"] if coverage["family"] == "member"
        )
        member["evidence_requirements"] = []

    @pytest.mark.parametrize("ordinal", (None, 0, True, "1", 1.0))
    def test_source_call_rejects_an_invalid_occurrence_ordinal(
        self, call_manifest_document: ImplementationManifestDocument, ordinal: bool | str | float | int | None
    ) -> None:
        document = call_manifest_document
        call = json.loads(document.payload)["calls"][0]
        if ordinal is None:
            del call["ordinal"]
        else:
            call["ordinal"] = ordinal

        with pytest.raises(ValidationError) as raised:
            TypeAdapter(SourceCall).validate_python(call)

        assert raised.value.errors()[0]["loc"] == ("ordinal",)

    @pytest.mark.parametrize(
        ("error_type", "family"),
        (
            (ArchitectureError, ModwireError),
            (UnknownFlowAnalyzerError, ArchitectureError),
            (ArchitectureConfigError, ModwireError),
            (ArchitectureConfigValidationError, ArchitectureConfigError),
            (ArchitectureShapeError, ModwireError),
            (ArchitectureShapeValidationError, ArchitectureShapeError),
            (CacheError, ModwireError),
            (CacheOwnershipError, CacheError),
            (CacheAccessError, CacheError),
            (CacheValidationError, CacheError),
            (CodeError, ModwireError),
            (CodeValidationError, CodeError),
            (PipelineError, ModwireError),
            (PipelineValidationError, PipelineError),
            (ConfigurationLoadError, PipelineError),
            (ExtractionError, ModwireError),
            (UnsupportedLanguageError, ExtractionError),
            (UnsupportedParserError, ExtractionError),
            (InvalidSourceRootError, ExtractionError),
            (SourceAccessError, ExtractionError),
            (SourceObservationInvalidatedError, ExtractionError),
            (DuplicateIdentityError, ExtractionError),
            (ExtractorError, ExtractionError),
            (ExtractorUnavailableError, ExtractorError),
            (ExtractorResourceError, ExtractorError),
            (ExtractorExecutionError, ExtractorError),
            (ExtractorContractError, ExtractorError),
            (SourceParseError, ExtractorError),
            (ImplementationManifestError, ModwireError),
            (UnsupportedManifestFormatError, ImplementationManifestError),
            (InvalidImplementationManifestError, ImplementationManifestError),
            (ImplementationManifestValidationError, ImplementationManifestError),
            (InitializationError, ModwireError),
            (InvalidInitializationTargetError, InitializationError),
        ),
    )
    def test_public_failure_types_follow_the_documented_taxonomy(
        self,
        error_type: type[ModwireError],
        family: type[BaseException],
    ) -> None:
        assert issubclass(error_type, family)
        assert issubclass(error_type, ModwireError)
        assert not issubclass(error_type, (RuntimeError, ValueError))

    def test_invalid_source_root_reports_the_rejected_public_input(self, native_source: NativeSource) -> None:
        missing = self.workspace / "example-missing"

        with pytest.raises(InvalidSourceRootError) as raised:
            self.application.generate_map(native_source.language, str(missing), self.scan_policy())

        assert raised.value.root == str(missing)

    def test_runtime_lookup_with_an_empty_path(self, native_source: NativeSource) -> None:
        result = self.failure_consumer(native_source.valid.parent, native_source.language, {**os.environ, "PATH": ""})
        assert result.returncode == 0, result.stderr
        if native_source.language == "python":
            assert json.loads(result.stdout) == {"type": "success"}
        else:
            assert json.loads(result.stdout) == {
                "executable": native_source.executable,
                "language": native_source.language,
                "type": "ExtractorUnavailableError",
            }

    def runtime_response(self, source: NativeSource, template: str, document: str) -> None:
        runtime = self.workspace / source.executable
        script = self.fixture_source(f"behavioral/runtime_failures/{template}.py.template")
        if source.language == "ruby":
            startup = self.fixture_source("behavioral/runtime_failures/ruby_startup.py.template")
            script = script.replace("import sys", startup, 1)
        runtime.write_text(
            script.replace("@PYTHON@", sys.executable).replace("@DOCUMENT@", repr(document)), encoding="utf-8"
        )
        runtime.chmod(0o755)
        with pytest.MonkeyPatch.context() as environment:
            environment.setenv("EXAMPLE_RUNTIME_PATH", os.environ["PATH"])
            environment.setenv("PATH", str(self.workspace))
            result = self.application.generate_map(source.language, source.valid.parent, self.scan_policy())
            assert source.language == "python"
            assert tuple(result.extraction.files) == (source.valid.name,)
            assert result.extraction.files[source.valid.name].declarations[0].name == "ExampleValue"

    @pytest.mark.parametrize(
        "scenario",
        (
            "empty",
            "list",
            "missing_code",
            "string_line",
            "boolean_line",
            "null_line",
            "zero_line",
            "extra_field",
            "wrong_code",
        ),
    )
    def test_malformed_typed_extractor_failure_reports_a_contract_violation(
        self, native_source: NativeSource, scenario: str
    ) -> None:
        template = self.fixture_source(f"behavioral/runtime_failures/{scenario}.json.template")
        document = (
            template.replace("@LANGUAGE@", native_source.language).replace("@PATH@", native_source.valid.name).strip()
        )
        if native_source.language == "python":
            self.runtime_response(native_source, "example_2", document)
        else:
            with pytest.raises(ExtractorContractError) as raised:
                self.runtime_response(native_source, "example_2", document)
            failure = raised.value
            assert failure.language == native_source.language
            assert failure.violation is ExtractorContractViolation.INVALID_OUTPUT

    @pytest.mark.parametrize(
        "template,diagnostic",
        (
            ("example_1", ""),
            ("example_3", "extractor failure document language does not match its runtime"),
            ("example_5", "extractor emitted multiple failure documents"),
        ),
    )
    def test_malformed_output_wrong_language_and_duplicate_failures_are_rejected(
        self, native_source: NativeSource, template: str, diagnostic: str
    ) -> None:
        document = (
            self.fixture_source("behavioral/runtime_failures/wrong_language.json.template")
            .replace("@PATH@", native_source.valid.name)
            .strip()
        )
        if native_source.language == "python":
            self.runtime_response(native_source, template, document)
        else:
            with pytest.raises(ExtractorContractError) as raised:
                self.runtime_response(native_source, template, document)
            failure = raised.value
            assert failure.language == native_source.language
            assert failure.violation is ExtractorContractViolation.INVALID_OUTPUT
            if diagnostic:
                assert failure.diagnostic == diagnostic

    def test_unmarked_extractor_failure_remains_an_execution_failure(self, native_source: NativeSource) -> None:
        if native_source.language == "python":
            self.runtime_response(native_source, "example_4", "")
        else:
            with pytest.raises(ExtractorExecutionError) as raised:
                self.runtime_response(native_source, "example_4", "")
            failure = raised.value
            assert failure.language == native_source.language
            assert failure.exit_code == 1

    def test_cache_access_reports_the_public_cache_path(self) -> None:
        cache_file = self.workspace / "example-cache-file"
        cache_file.write_text("example", encoding="utf-8")
        options = self.cache_options("example-cache-access").model_copy(update={"directory": str(cache_file)})

        with pytest.raises(CacheAccessError) as raised:
            self.application.clear_cache(options)

        assert raised.value.path == str(cache_file)

    def test_unsupported_manifest_format_reports_registered_formats(self, native_source: NativeSource) -> None:
        root = self.repository / "tests/fixtures/implementation_manifest" / native_source.language / "canonical"

        format = ManifestFormat(id="example-unsupported", media_type="application/example")
        code_map = self.application.generate_map(native_source.language, root, self.scan_policy())

        with pytest.raises(UnsupportedManifestFormatError) as raised:
            self.application.implementation_manifest(code_map, format)

        assert raised.value.format == format
        assert tuple(item.id for item in raised.value.supported_formats) == ("canonical-json",)

    @pytest.mark.parametrize(
        "path",
        (
            ("source_manifest", "digest_algorithm"),
            ("symbols", 0, "kind"),
            ("symbols", 0, "visibility"),
            ("callables", 0, "callable_kind"),
            ("parameters", 0, "kind"),
            ("annotations", 0, "role"),
            ("dependencies", 0, "target_kind"),
            ("dependencies", 0, "resolution"),
        ),
    )
    def test_manifest_rejects_unknown_closed_vocabulary_values(
        self,
        native_source: NativeSource,
        path: tuple[str | int, ...],
        canonical_manifest: ImplementationManifestDocument,
    ) -> None:
        document = canonical_manifest
        format = document.format
        payload: dict[str, Any] = json.loads(document.payload)
        if path[0] == "annotations" and native_source.language in ("typescript", "ruby"):
            assert payload["annotations"] == []
            return
        target: Any = payload
        for segment in path[:-1]:
            target = target[segment]
        target[path[-1]] = "example_invalid"
        invalid_payload = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        invalid_document = ImplementationManifestDocument(
            format=format,
            payload=invalid_payload,
            algorithm=DigestAlgorithm.SHA256,
            digest=hashlib.sha256(invalid_payload.encode("utf-8")).hexdigest(),
        )

        with pytest.raises(InvalidImplementationManifestError) as raised:
            self.application.read_implementation_manifest(invalid_document)
        assert raised.value.format_id == format.id

    def test_manifest_without_assigned_value_evidence_is_rejected(
        self, canonical_manifest: ImplementationManifestDocument
    ) -> None:
        document = canonical_manifest
        format = document.format
        payload = json.loads(document.payload)
        payload["attributes"][0]["assigned_values"] = []
        invalid_payload = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        invalid_document = ImplementationManifestDocument(
            format=format,
            payload=invalid_payload,
            algorithm=DigestAlgorithm.SHA256,
            digest=hashlib.sha256(invalid_payload.encode("utf-8")).hexdigest(),
        )

        with pytest.raises(InvalidImplementationManifestError) as raised:
            self.application.read_implementation_manifest(invalid_document)
        assert raised.value.format_id == format.id

    @pytest.mark.parametrize("field", ("source_callable_id", "target_callable_id"))
    def test_manifest_rejects_calls_with_unknown_callable_references(
        self, call_manifest_document: ImplementationManifestDocument, field: str
    ) -> None:
        document = call_manifest_document
        invalid = self.tampered_document(
            document,
            lambda payload: payload["calls"][0][field].__setitem__("qualified_name", "example_missing_callable"),
        )

        with pytest.raises(InvalidImplementationManifestError) as raised:
            self.application.read_implementation_manifest(invalid)

        assert raised.value.reason == "document payload does not satisfy the implementation manifest schema"
        assert raised.value.format_id == document.format.id

    def test_manifest_rejects_a_call_from_an_unknown_source(
        self, call_manifest_document: ImplementationManifestDocument
    ) -> None:
        document = call_manifest_document
        invalid = self.tampered_document(
            document,
            lambda payload: payload["calls"][0].__setitem__("source_id", "src/example-missing.py"),
        )

        with pytest.raises(InvalidImplementationManifestError) as raised:
            self.application.read_implementation_manifest(invalid)

        assert raised.value.reason == "document payload does not satisfy the implementation manifest schema"
        assert raised.value.format_id == document.format.id

    def test_manifest_rejects_a_call_target_that_contradicts_its_resolution(
        self, call_manifest_document: ImplementationManifestDocument
    ) -> None:
        document = call_manifest_document
        invalid = self.tampered_document(
            document,
            lambda payload: payload["calls"][0].__setitem__("resolution", "external"),
        )

        with pytest.raises(InvalidImplementationManifestError) as raised:
            self.application.read_implementation_manifest(invalid)

        assert raised.value.reason == "document payload does not satisfy the implementation manifest schema"
        assert raised.value.format_id == document.format.id

    def test_manifest_rejects_a_call_owned_by_another_source_callable(self, native_source: NativeSource) -> None:
        fixtures = self.repository / "tests/fixtures/implementation_manifest" / native_source.language
        (caller,) = (fixtures / "calls/src").glob(f"*{native_source.suffix}")
        (other,) = (fixtures / "no_calls/src").glob(f"*{native_source.suffix}")
        other_id = native_source.path("src/example_other")
        root = self.project({native_source.path("src/example_calls"): caller.read_text(), other_id: other.read_text()})
        format = self.application.implementation_manifest_formats()[0]
        document = self.application.implementation_manifest(
            self.application.generate_map(native_source.language, root, self.scan_policy()),
            format,
        )
        invalid = self.tampered_document(
            document,
            lambda payload: payload["calls"][0].__setitem__(
                "source_callable_id",
                next(item["symbol_id"] for item in payload["callables"] if item["symbol_id"]["source_id"] == other_id),
            ),
        )

        with pytest.raises(InvalidImplementationManifestError) as raised:
            self.application.read_implementation_manifest(invalid)

        assert raised.value.reason == "document payload does not satisfy the implementation manifest schema"
        assert raised.value.format_id == document.format.id

    def test_manifest_rejects_the_previous_schema_even_with_current_evidence(
        self, call_manifest_document: ImplementationManifestDocument
    ) -> None:
        document = call_manifest_document
        invalid = self.tampered_document(document, lambda payload: payload.update(schema_version=13))
        with pytest.raises(InvalidImplementationManifestError) as error:
            self.application.read_implementation_manifest(invalid)
        assert error.value.format_id == document.format.id
        assert error.value.reason == "document payload does not satisfy the implementation manifest schema"

    def test_manifest_rejects_non_canonical_call_order(
        self, call_manifest_document: ImplementationManifestDocument
    ) -> None:
        document = call_manifest_document
        invalid = self.tampered_document(document, lambda payload: payload["calls"].reverse())

        with pytest.raises(InvalidImplementationManifestError) as raised:
            self.application.read_implementation_manifest(invalid)

        assert raised.value.reason == "document payload does not satisfy the implementation manifest schema"
        assert raised.value.format_id == document.format.id

    def test_manifest_rejects_duplicate_call_facts(
        self, call_manifest_document: ImplementationManifestDocument
    ) -> None:
        document = call_manifest_document
        invalid = self.tampered_document(document, lambda payload: payload["calls"].append(payload["calls"][0]))

        with pytest.raises(InvalidImplementationManifestError) as raised:
            self.application.read_implementation_manifest(invalid)

        assert raised.value.reason == "document payload does not satisfy the implementation manifest schema"
        assert raised.value.format_id == document.format.id

    def test_manifest_rejects_duplicate_call_occurrence_identities(
        self, call_manifest_document: ImplementationManifestDocument
    ) -> None:
        document = call_manifest_document

        invalid = self.tampered_document(document, self.repeat_identity_with_different_evidence)

        with pytest.raises(InvalidImplementationManifestError) as raised:
            self.application.read_implementation_manifest(invalid)

        assert raised.value.reason == "document payload does not satisfy the implementation manifest schema"
        assert raised.value.format_id == document.format.id

    def test_manifest_translates_nested_code_contract_failures(
        self, call_manifest_document: ImplementationManifestDocument
    ) -> None:
        document = call_manifest_document

        invalid = self.tampered_document(document, self.remove_relationship_evidence)

        with pytest.raises(InvalidImplementationManifestError) as raised:
            self.application.read_implementation_manifest(invalid)

        assert raised.value.reason == "document payload does not satisfy the implementation manifest schema"
        assert raised.value.format_id == document.format.id

    def test_invalid_source_syntax_reports_the_source_location_and_diagnostic(
        self, native_source: NativeSource
    ) -> None:
        root = self.project({native_source.path("src/example"): native_source.invalid.read_text()})

        with pytest.raises(SourceParseError) as raised:
            self.application.generate_map(native_source.language, root, self.scan_policy())

        assert raised.value.language == native_source.language
        assert raised.value.path.endswith(native_source.path("src/example"))
        assert raised.value.line >= 1
        assert raised.value.column > 0
        assert raised.value.diagnostic

    def test_missing_configuration_reports_the_public_path_and_access_failure(self) -> None:
        dot_dir = self.workspace / "example-missing-configuration"
        dot_dir.mkdir()

        with pytest.raises(ConfigurationLoadError) as raised:
            self.application.load_configuration(str(dot_dir))

        assert raised.value.violation is PipelineViolation.CONFIGURATION_ACCESS_FAILED
        assert raised.value.subject == str(dot_dir / "architecture.yaml")

    def test_malformed_configuration_reports_the_public_path_and_diagnostic(self) -> None:
        dot_dir = self.workspace / "example-malformed-configuration"
        dot_dir.mkdir()
        configuration = dot_dir / "architecture.yaml"
        configuration.write_text(self.fixture_source("behavioral/configuration/malformed.yaml"), encoding="utf-8")

        with pytest.raises(ConfigurationLoadError) as raised:
            self.application.load_configuration(str(dot_dir))

        assert raised.value.violation is PipelineViolation.CONFIGURATION_PARSE_FAILED
        assert raised.value.subject == str(configuration)

    def test_invalid_configuration_file_reports_a_domain_validation_failure(self) -> None:
        dot_dir = self.workspace / "example-invalid-configuration"
        dot_dir.mkdir()
        configuration = dot_dir / "architecture.yaml"
        configuration.write_text(self.fixture_source("behavioral/configuration/empty_realms.yaml"), encoding="utf-8")

        with pytest.raises(ArchitectureConfigValidationError) as raised:
            self.application.load_configuration(str(dot_dir))

        assert raised.value.violation is ArchitectureConfigViolation.INVALID_CONFIGURATION
        assert raised.value.subject == str(configuration)

    def test_invalid_configuration_is_rejected(self) -> None:
        with pytest.raises(ArchitectureConfigValidationError) as raised:
            self.application.configure({"shape": {"realms": [{"name": "", "match": "src"}]}})

        assert raised.value.violation is ArchitectureConfigViolation.INVALID_CONFIGURATION
        assert raised.value.subject == "architecture configuration"

    def test_configuration_does_not_leak_between_calls(self, native_language: str) -> None:
        if native_language != "python":
            root = self.repository / "tests/fixtures/shape" / native_language
            mapped = self.application.generate_queryable_map(native_language, root, self.scan_policy())

            for limit, expected in ((1, {"example_method"}), (2, set()), (1, {"example_method"})):
                rules = {"max_declared_args": limit}
                config = self.application.configure(
                    {"shape": {"realms": [{"name": "example-source", "match": "src", "shape": rules}]}}
                )
                report = next(
                    item
                    for item in self.application.analyze(mapped, config)
                    if item.metadata.id == "architecture.violations.shape"
                )
                assert {
                    item.symbol_name for item in report.violations if item.rule_name == "max_declared_args"
                } == expected
            return
        code_map = self.application.generate_queryable_map(
            "python",
            self.project(
                self.fixture_files("behavioral/application/01_attacks/configuration_does_not_leak_between_calls")
            ),
            self.scan_policy(),
        )
        strict = self.application.configure({"shape": {"realms": [{"name": "example-source", "match": "src"}]}})
        permissive = self.application.configure(
            {"shape": {"realms": [{"name": "example-source", "match": "src", "shape": {"max_functions_per_file": 1}}]}}
        )
        strict_reports = self.application.analyze(code_map, strict)
        permissive_reports = self.application.analyze(code_map, permissive)
        assert next(item for item in strict_reports if item.metadata.id == "architecture.violations.shape").violations
        assert not next(
            item for item in permissive_reports if item.metadata.id == "architecture.violations.shape"
        ).violations
        assert self.application.analyze(code_map, strict) == strict_reports
