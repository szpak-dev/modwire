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

from ..support.extractor_contract_failure import ExtractorContractFailure
from ..support.extractor_execution_failure import ExtractorExecutionFailure
from .base_test import ApplicationTestCase


class TestModwireApplicationAttacks(ApplicationTestCase):
    def call_manifest_document(self, *, two_calls: bool) -> ImplementationManifestDocument:
        fixture = "two_calls.py" if two_calls else "one_call.py"
        root = self.project({"src/example.py": self.fixture_source(f"behavioral/application/call_manifest/{fixture}")})
        format = self.application.implementation_manifest_formats()[0]
        return self.application.implementation_manifest(
            self.application.generate_map("python", root, self.scan_policy()),
            format,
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
    def test_source_call_rejects_an_invalid_occurrence_ordinal(self, ordinal: bool | str | float | int | None) -> None:
        document = self.call_manifest_document(two_calls=False)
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

    def test_invalid_source_root_reports_the_rejected_public_input(self) -> None:
        missing = self.workspace / "example-missing"

        with pytest.raises(InvalidSourceRootError) as raised:
            self.application.generate_map("python", str(missing), self.scan_policy())

        assert raised.value.root == str(missing)

    @pytest.mark.parametrize(
        ("language", "executable"),
        (("typescript", "node"), ("java", "java"), ("ruby", "ruby")),
    )
    def test_unavailable_extractor_reports_the_runtime_contract(self, language: str, executable: str) -> None:
        root = self.repository / "tests/fixtures/extraction_lifecycle" / language / "valid"

        result = self.failure_consumer(root, language, {**os.environ, "PATH": ""})

        assert result.returncode == 0, result.stderr
        assert json.loads(result.stdout) == {
            "executable": executable,
            "language": language,
            "type": "ExtractorUnavailableError",
        }

    def test_invalid_extractor_output_reports_a_contract_violation(self) -> None:
        root = self.project(
            self.fixture_files(
                "behavioral/application/01_attacks/invalid_extractor_output_reports_a_contract_violation"
            )
        )
        runtime_directory = self.workspace / "example-runtime"
        runtime_directory.mkdir()
        runtime = runtime_directory / "node"
        runtime.write_text(
            self.fixture_source("behavioral/runtime_failures/example_1.py.template").replace(
                "@PYTHON@", sys.executable
            ),
            encoding="utf-8",
        )
        runtime.chmod(0o755)

        result = self.failure_consumer(root, "typescript", {**os.environ, "PATH": str(runtime_directory)})

        assert result.returncode == 0, result.stderr
        failure = ExtractorContractFailure.model_validate_json(result.stdout)
        assert failure.language == "typescript"
        assert failure.violation is ExtractorContractViolation.INVALID_OUTPUT

    @pytest.mark.parametrize(
        "document",
        (
            "{}",
            '["source_parse"]',
            '{"language":"typescript","path":"example.ts","line":1,"column":1,"diagnostic":"invalid"}',
            '{"code":"source_parse","language":"typescript","path":"example.ts","line":"1","column":1,"diagnostic":"invalid"}',
            '{"code":"source_parse","language":"typescript","path":"example.ts","line":true,"column":1,"diagnostic":"invalid"}',
            '{"code":"source_parse","language":"typescript","path":"example.ts","line":null,"column":1,"diagnostic":"invalid"}',
            '{"code":"source_parse","language":"typescript","path":"example.ts","line":0,"column":1,"diagnostic":"invalid"}',
            '{"code":"source_parse","language":"typescript","path":"example.ts","line":1,"column":1,"diagnostic":"invalid","extra":"forbidden"}',
        ),
    )
    def test_malformed_typed_extractor_failure_reports_a_contract_violation(self, document: str) -> None:
        root = self.project(
            self.fixture_files(
                "behavioral/application/01_attacks/malformed_typed_extractor_failure_reports_a_contract_violation"
            )
        )
        runtime_directory = self.workspace / "example-malformed-failure-runtime"
        runtime_directory.mkdir()
        runtime = runtime_directory / "node"
        runtime.write_text(
            self.fixture_source("behavioral/runtime_failures/example_2.py.template")
            .replace("@PYTHON@", sys.executable)
            .replace("@DOCUMENT@", repr(document)),
            encoding="utf-8",
        )
        runtime.chmod(0o755)

        result = self.failure_consumer(root, "typescript", {**os.environ, "PATH": str(runtime_directory)})

        assert result.returncode == 0, result.stderr
        failure = ExtractorContractFailure.model_validate_json(result.stdout)
        assert failure.language == "typescript"
        assert failure.violation is ExtractorContractViolation.INVALID_OUTPUT

    def test_extractor_failure_language_must_match_its_runtime(self) -> None:
        root = self.project(
            self.fixture_files("behavioral/application/01_attacks/extractor_failure_language_must_match_its_runtime")
        )
        runtime_directory = self.workspace / "example-wrong-language-runtime"
        runtime_directory.mkdir()
        runtime = runtime_directory / "node"
        document = (
            '{"code":"source_parse","language":"python","path":"example.ts","line":1,"column":1,"diagnostic":"invalid"}'
        )
        runtime.write_text(
            self.fixture_source("behavioral/runtime_failures/example_3.py.template")
            .replace("@PYTHON@", sys.executable)
            .replace("@DOCUMENT@", repr(document)),
            encoding="utf-8",
        )
        runtime.chmod(0o755)

        result = self.failure_consumer(root, "typescript", {**os.environ, "PATH": str(runtime_directory)})

        assert result.returncode == 0, result.stderr
        failure = ExtractorContractFailure.model_validate_json(result.stdout)
        assert failure.violation is ExtractorContractViolation.INVALID_OUTPUT
        assert failure.diagnostic == "extractor failure document language does not match its runtime"

    def test_unmarked_extractor_failure_remains_an_execution_failure(self) -> None:
        root = self.project(
            self.fixture_files(
                "behavioral/application/01_attacks/unmarked_extractor_failure_remains_an_execution_failure"
            )
        )
        runtime_directory = self.workspace / "example-unmarked-failure-runtime"
        runtime_directory.mkdir()
        runtime = runtime_directory / "node"
        runtime.write_text(
            self.fixture_source("behavioral/runtime_failures/example_4.py.template").replace(
                "@PYTHON@", sys.executable
            ),
            encoding="utf-8",
        )
        runtime.chmod(0o755)

        result = self.failure_consumer(root, "typescript", {**os.environ, "PATH": str(runtime_directory)})

        assert result.returncode == 0, result.stderr
        failure = ExtractorExecutionFailure.model_validate_json(result.stdout)
        assert failure.language == "typescript"
        assert failure.exit_code == 1

    def test_multiple_typed_extractor_failures_report_a_contract_violation(self) -> None:
        root = self.project(
            self.fixture_files(
                "behavioral/application/01_attacks/multiple_typed_extractor_failures_report_a_contract_violation"
            )
        )
        runtime_directory = self.workspace / "example-multiple-failure-runtime"
        runtime_directory.mkdir()
        runtime = runtime_directory / "node"
        runtime.write_text(
            self.fixture_source("behavioral/runtime_failures/example_5.py.template").replace(
                "@PYTHON@", sys.executable
            ),
            encoding="utf-8",
        )
        runtime.chmod(0o755)

        result = self.failure_consumer(root, "typescript", {**os.environ, "PATH": str(runtime_directory)})

        assert result.returncode == 0, result.stderr
        failure = ExtractorContractFailure.model_validate_json(result.stdout)
        assert failure.language == "typescript"
        assert failure.violation is ExtractorContractViolation.INVALID_OUTPUT
        assert failure.diagnostic == "extractor emitted multiple failure documents"

    def test_cache_access_reports_the_public_cache_path(self) -> None:
        cache_file = self.workspace / "example-cache-file"
        cache_file.write_text("example", encoding="utf-8")
        options = self.cache_options("example-cache-access").model_copy(update={"directory": str(cache_file)})

        with pytest.raises(CacheAccessError) as raised:
            self.application.clear_cache(options)

        assert raised.value.path == str(cache_file)

    def test_unsupported_manifest_format_reports_registered_formats(self) -> None:
        root = self.project(
            self.fixture_files(
                "behavioral/application/01_attacks/unsupported_manifest_format_reports_registered_formats"
            )
        )
        format = ManifestFormat(id="example-unsupported", media_type="application/example")
        code_map = self.application.generate_map("python", root, self.scan_policy())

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
    def test_manifest_rejects_unknown_closed_vocabulary_values(self, path: tuple[str | int, ...]) -> None:
        root = self.project(
            self.fixture_files("behavioral/application/01_attacks/manifest_rejects_unknown_closed_vocabulary_values")
        )
        format = self.application.implementation_manifest_formats()[0]
        document = self.application.implementation_manifest(
            self.application.generate_map("python", root, self.scan_policy()), format
        )
        payload: dict[str, Any] = json.loads(document.payload)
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

    def test_manifest_without_assigned_value_evidence_is_rejected(self) -> None:
        root = self.project(
            self.fixture_files("behavioral/application/01_attacks/manifest_without_assigned_value_evidence_is_rejected")
        )
        format = self.application.implementation_manifest_formats()[0]
        document = self.application.implementation_manifest(
            self.application.generate_map("python", root, self.scan_policy()), format
        )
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
    def test_manifest_rejects_calls_with_unknown_callable_references(self, field: str) -> None:
        document = self.call_manifest_document(two_calls=False)
        invalid = self.tampered_document(
            document,
            lambda payload: payload["calls"][0][field].__setitem__("qualified_name", "example_missing_callable"),
        )

        with pytest.raises(InvalidImplementationManifestError) as raised:
            self.application.read_implementation_manifest(invalid)

        assert raised.value.reason == "document payload does not satisfy the implementation manifest schema"
        assert raised.value.format_id == document.format.id

    def test_manifest_rejects_a_call_from_an_unknown_source(self) -> None:
        document = self.call_manifest_document(two_calls=False)
        invalid = self.tampered_document(
            document,
            lambda payload: payload["calls"][0].__setitem__("source_id", "src/example-missing.py"),
        )

        with pytest.raises(InvalidImplementationManifestError) as raised:
            self.application.read_implementation_manifest(invalid)

        assert raised.value.reason == "document payload does not satisfy the implementation manifest schema"
        assert raised.value.format_id == document.format.id

    def test_manifest_rejects_a_call_target_that_contradicts_its_resolution(self) -> None:
        document = self.call_manifest_document(two_calls=False)
        invalid = self.tampered_document(
            document,
            lambda payload: payload["calls"][0].__setitem__("resolution", "external"),
        )

        with pytest.raises(InvalidImplementationManifestError) as raised:
            self.application.read_implementation_manifest(invalid)

        assert raised.value.reason == "document payload does not satisfy the implementation manifest schema"
        assert raised.value.format_id == document.format.id

    def test_manifest_rejects_a_call_owned_by_another_source_callable(self) -> None:
        root = self.project(
            self.fixture_files(
                "behavioral/application/01_attacks/manifest_rejects_a_call_owned_by_another_source_callable"
            )
        )
        format = self.application.implementation_manifest_formats()[0]
        document = self.application.implementation_manifest(
            self.application.generate_map("python", root, self.scan_policy()),
            format,
        )
        invalid = self.tampered_document(
            document,
            lambda payload: payload["calls"][0].__setitem__(
                "source_callable_id",
                next(
                    item["symbol_id"]
                    for item in payload["callables"]
                    if item["symbol_id"]["qualified_name"] == "other_callable"
                ),
            ),
        )

        with pytest.raises(InvalidImplementationManifestError) as raised:
            self.application.read_implementation_manifest(invalid)

        assert raised.value.reason == "document payload does not satisfy the implementation manifest schema"
        assert raised.value.format_id == document.format.id

    def test_manifest_rejects_the_previous_schema_even_with_current_evidence(self) -> None:
        document = self.call_manifest_document(two_calls=False)
        invalid = self.tampered_document(document, lambda payload: payload.update(schema_version=13))
        with pytest.raises(InvalidImplementationManifestError) as error:
            self.application.read_implementation_manifest(invalid)
        assert error.value.format_id == document.format.id
        assert error.value.reason == "document payload does not satisfy the implementation manifest schema"

    def test_manifest_rejects_non_canonical_call_order(self) -> None:
        document = self.call_manifest_document(two_calls=True)
        invalid = self.tampered_document(document, lambda payload: payload["calls"].reverse())

        with pytest.raises(InvalidImplementationManifestError) as raised:
            self.application.read_implementation_manifest(invalid)

        assert raised.value.reason == "document payload does not satisfy the implementation manifest schema"
        assert raised.value.format_id == document.format.id

    def test_manifest_rejects_duplicate_call_facts(self) -> None:
        document = self.call_manifest_document(two_calls=False)
        invalid = self.tampered_document(document, lambda payload: payload["calls"].append(payload["calls"][0]))

        with pytest.raises(InvalidImplementationManifestError) as raised:
            self.application.read_implementation_manifest(invalid)

        assert raised.value.reason == "document payload does not satisfy the implementation manifest schema"
        assert raised.value.format_id == document.format.id

    def test_manifest_rejects_duplicate_call_occurrence_identities(self) -> None:
        document = self.call_manifest_document(two_calls=False)

        invalid = self.tampered_document(document, self.repeat_identity_with_different_evidence)

        with pytest.raises(InvalidImplementationManifestError) as raised:
            self.application.read_implementation_manifest(invalid)

        assert raised.value.reason == "document payload does not satisfy the implementation manifest schema"
        assert raised.value.format_id == document.format.id

    def test_manifest_translates_nested_code_contract_failures(self) -> None:
        document = self.call_manifest_document(two_calls=False)

        invalid = self.tampered_document(document, self.remove_relationship_evidence)

        with pytest.raises(InvalidImplementationManifestError) as raised:
            self.application.read_implementation_manifest(invalid)

        assert raised.value.reason == "document payload does not satisfy the implementation manifest schema"
        assert raised.value.format_id == document.format.id

    def test_invalid_python_syntax_reports_the_source_location_and_diagnostic(self) -> None:
        root = self.project(
            self.fixture_files(
                "behavioral/application/01_attacks/invalid_python_syntax_reports_the_source_location_and_diagnostic"
            )
        )

        with pytest.raises(SourceParseError) as raised:
            self.application.generate_map("python", root, self.scan_policy())

        assert raised.value.language == "python"
        assert raised.value.path.endswith("src/example.py")
        assert raised.value.line == 1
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

    def test_configuration_does_not_leak_between_calls(self) -> None:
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
