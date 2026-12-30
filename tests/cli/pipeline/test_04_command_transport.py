import os
import shutil

import pytest

from modwire.application import (
    CodeMap,
    CodeValidationError,
    CodeViolation,
    ExtractorContractError,
    ExtractorContractViolation,
    SourceParseError,
    SourceTypeKind,
)

from ...support.native_source import NativeSource
from ..base_test import CliTestCase


class TestRuntimeFailuresAndRecovery(CliTestCase):
    def test_scan_rejects_runtime_output_that_uses_the_enum_owner_as_its_member(
        self, native_language: str, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        if native_language != "typescript":
            root = self.repository / "tests/fixtures"
            group = "enum_type_arguments" if native_language == "python" else "tuple_enum"
            runtime = self.project({"node": self.fixture_source("runtime_environment/wrong-enum-member")})
            (runtime / "node").chmod(0o755)
            with monkeypatch.context() as environment:
                environment.setenv("PATH", str(runtime), prepend=os.pathsep)
                result = self.application.generate_map(
                    native_language, root / group / native_language, self.scan_policy()
                )
            assert result == self.application.generate_map(
                native_language, root / group / native_language, self.scan_policy()
            )
            document = result.model_dump(mode="json")
            if native_language == "python":
                fields = next(
                    item
                    for item in document["extraction"]["files"]["example.py"]["declarations"]
                    if item["name"] == "ExampleFields"
                )
                form = next(item for item in fields["properties"] if item["name"] == "example_single")["type"]["root"][
                    "children"
                ][0]["form"]
                assert form["kind"] == "enum_member" and form["owner_declaration_id"] != form["member_declaration_id"]
                form["member_declaration_id"] = form["owner_declaration_id"]
                expected = CodeViolation.UNKNOWN_ENUM_MEMBER_REFERENCE
            else:
                assert result.producer.extractor.type_forms[SourceTypeKind.ENUM_MEMBER].value == "unsupported"
                owner_name = "ExampleOrdinary" if native_language == "php" else "ExampleValues"
                name = "@example_int" if native_language == "ruby" else "EXAMPLE_INT"
                owner = next(
                    item
                    for source in document["extraction"]["files"].values()
                    for item in source["declarations"]
                    if item["declaration_id"]["qualified_name"].split(".")[-1] == owner_name
                )
                prop = next(item for item in owner["properties"] if item["name"] == name)
                prop["type"] = {
                    "root": {
                        "form": {
                            "kind": "enum_member",
                            "owner_declaration_id": owner["declaration_id"],
                            "member_declaration_id": prop["declaration_id"],
                        },
                        "children": [],
                    },
                    "limitations": [],
                }
                expected = CodeViolation.OBSERVED_TYPE_WITH_UNSUPPORTED_CAPABILITY
            with pytest.raises(CodeValidationError) as rejected:
                CodeMap.model_validate(document)
            assert rejected.value.violation is expected
            assert CodeMap.model_validate_json(result.to_json()) == result
            return
        source = self.repository / "tests/fixtures/enum_type_arguments/typescript"
        real_node = shutil.which("node")
        assert real_node is not None
        runtime = self.project({"node": self.fixture_source("runtime_environment/wrong-enum-member")})
        (runtime / "node").chmod(0o755)
        with monkeypatch.context() as environment:
            environment.setenv("EXAMPLE_NODE", real_node)
            environment.setenv("PATH", str(runtime), prepend=os.pathsep)
            with pytest.raises(CodeValidationError) as error:
                self.application.generate_map("typescript", source, self.scan_policy())
        assert error.value.violation is CodeViolation.UNKNOWN_ENUM_MEMBER_REFERENCE

        recovered = self.application.generate_map("typescript", source, self.scan_policy())
        declarations = {item.name: item for item in recovered.extraction.files["example.ts"].declarations}
        owner = declarations["ExampleFirst"]
        member = next(prop for prop in owner.properties if prop.name == "EXAMPLE_END")
        observed = next(
            prop.type.root.form for prop in declarations["ExampleFields"].properties if prop.name == "example_single"
        )
        assert observed.kind is SourceTypeKind.ENUM_MEMBER
        assert (observed.owner_declaration_id, observed.member_declaration_id) == (
            owner.declaration_id,
            member.declaration_id,
        )

    @pytest.mark.parametrize("output", ("{", "[]", "null", "example invalid output"))
    def test_invalid_runtime_output_is_rejected_and_real_runtime_recovers(
        self, native_source: NativeSource, output: str
    ) -> None:
        language = native_source.language
        sources = native_source.valid.parent
        runtime = self.workspace / "runtime"
        runtime.mkdir()
        executable = runtime / native_source.executable
        shutil.copyfile(self.repository / "tests/fixtures/runtime_environment/invalid-output", executable)
        executable.chmod(0o755)
        with pytest.MonkeyPatch.context() as environment:
            environment.setenv("PATH", str(runtime), prepend=os.pathsep)
            environment.setenv("EXAMPLE_RUNTIME_OUTPUT", output)
            if language == "python":
                isolated = self.application.generate_map(language, sources, self.scan_policy())
                assert tuple(isolated.extraction.files) == (native_source.valid.name,)
            else:
                with pytest.raises(ExtractorContractError) as raised:
                    self.application.generate_map(language, sources, self.scan_policy())
                assert raised.value.language == language
                assert raised.value.violation is ExtractorContractViolation.INVALID_OUTPUT
        recovered = self.application.generate_map(language, str(sources), self.scan_policy())
        assert len(recovered.extraction.files) == 1
        assert next(iter(recovered.extraction.files.values())).declarations[0].name == "ExampleValue"

    @pytest.mark.parametrize("invalid_position", (0, 1, 2))
    def test_invalid_source_at_each_position_recovers_without_partial_results(
        self, native_source: NativeSource, invalid_position: int
    ) -> None:
        language = native_source.language
        valid_root = self.repository / "tests/fixtures/implementation_manifest" / language / "calls/src"
        (valid,) = valid_root.glob(f"*{native_source.suffix}")
        names = tuple(native_source.path(f"Example{index}") for index in range(3))
        for index, name in enumerate(names):
            shutil.copyfile(native_source.invalid if index == invalid_position else valid, self.workspace / name)
        with pytest.raises(SourceParseError) as raised:
            self.application.generate_map(language, self.workspace, self.scan_policy())
        assert raised.value.path.endswith(names[invalid_position])
        shutil.copyfile(valid, self.workspace / names[invalid_position])
        recovered = self.application.generate_map(language, self.workspace, self.scan_policy())
        assert tuple(recovered.extraction.files) == names
        assert all(len(source.calls) == 2 for source in recovered.extraction.files.values())

    def test_mixed_sources_keep_their_own_facts_across_repeated_scans(self, native_source: NativeSource) -> None:
        fixture = self.repository / "tests/fixtures/call_occurrences" / native_source.language
        mixed, regular = sorted(
            fixture.glob(f"*{native_source.suffix}"), key=lambda path: "mixed" not in path.stem.lower()
        )
        names = tuple(native_source.path(f"Example{index}") for index in range(6))
        for name, source in zip(names, (mixed, regular) * 3, strict=True):
            shutil.copyfile(source, self.workspace / name)
        first = self.application.generate_map(native_source.language, self.workspace, self.scan_policy())
        repeated = self.application.generate_map(native_source.language, self.workspace, self.scan_policy())
        assert tuple(first.extraction.files) == names
        assert tuple(len(source.calls) for source in first.extraction.files.values()) == (3, 2) * 3
        if native_source.language == "java":
            assert first.extraction.files[names[0]].declarations[0].name == "ExampleMixedCalls"
            assert first.extraction.files[names[1]].declarations[0].name == "ExampleCalls"
        assert repeated == first

    def test_removing_an_invalid_source_recovers_the_two_valid_sources(self, native_source: NativeSource) -> None:
        first = native_source.path("example")
        second = native_source.path("example_second")
        invalid = self.workspace / native_source.path("example_invalid")
        valid = native_source.valid.read_text()
        self.write_files({first: valid, second: valid.replace("ExampleValue", "ExampleOther")})
        shutil.copyfile(native_source.invalid, invalid)
        with pytest.raises(SourceParseError) as raised:
            self.application.generate_map(native_source.language, self.workspace, self.scan_policy())
        assert raised.value.path.endswith(invalid.name)
        invalid.unlink()
        recovered = self.application.generate_map(native_source.language, self.workspace, self.scan_policy())
        assert tuple(recovered.extraction.files) == (first, second)
        assert recovered.extraction.files[first].declarations[0].name == "ExampleValue"
        assert recovered.extraction.files[second].declarations[0].name == "ExampleOther"

    @pytest.mark.parametrize("language", ("python", "typescript", "php", "java", "ruby"))
    def test_empty_project_returns_an_empty_map(self, language: str) -> None:
        result = self.application.generate_map(language, str(self.workspace), self.scan_policy())

        assert not result.extraction.files
        assert not result.extraction.manifest.sources
        assert not result.dependency_graph.nodes
        assert not result.dependency_graph.edges
