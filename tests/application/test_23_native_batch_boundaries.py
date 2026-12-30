from pathlib import Path

import pytest

from modwire.application import (
    CodeMap,
    FileId,
    SourceBindingKind,
    SourceParseError,
    SourceUnresolvedReason,
)

from ..support.native_source import NativeSource
from .base_test import ApplicationTestCase


class TestNativeBatchBoundaries(ApplicationTestCase):
    fixtures = "behavioral/application/23_native_batch_boundaries"

    @pytest.mark.parametrize(
        "language,extension",
        (("python", "py"), ("typescript", "ts"), ("php", "php"), ("java", "java"), ("ruby", "rb")),
    )
    def test_late_parse_failure_preserves_the_first_diagnostic_and_repaired_sources(
        self, language: str, extension: str
    ) -> None:
        valid = self.fixture_source(f"{self.fixtures}/{language}/valid.{extension}.template")
        broken = self.fixture_source(f"{self.fixtures}/{language}/broken.{extension}")
        files = {f"Example{index:02}.{extension}": valid.replace("@INDEX@", str(index)) for index in range(12)}
        root = self.project(files)
        for index in (8, 11):
            (root / f"Example{index:02}.{extension}").write_text(broken, encoding="utf-8")
        for index in (8, 11):
            name = f"Example{index:02}.{extension}"
            with pytest.raises(SourceParseError) as error:
                self.application.generate_map(language, root, self.scan_policy())
            assert error.value.language == language
            assert Path(error.value.path).name == name
            assert error.value.line >= 1 and error.value.column >= 1
            (root / name).write_text(files[name], encoding="utf-8")

        recovered = self.application.generate_map(language, root, self.scan_policy())
        assert tuple(recovered.extraction.files) == tuple(files)
        for index, source in enumerate(recovered.extraction.files.values()):
            (owner,) = source.declarations
            (method,) = owner.methods
            (call,) = source.calls
            assert owner.name == f"Example{index}"
            assert call.source_id == source.file_id == method.declaration_id.source_id
            assert call.source_callable_id == method.declaration_id and call.ordinal == 1

    def test_aliases_capture_the_binding_at_the_alias_site_and_never_cross_owners(self, native_language: str) -> None:
        if native_language != "ruby":
            root = self.repository / "tests/fixtures/structural_fidelity" / native_language
            observed = self.application.generate_map(native_language, root, self.scan_policy())
            sources = observed.extraction.files.values()
            assert any(item.canonical_callables() for item in sources)
            assert all(not item.callable_aliases for item in sources)
            assert CodeMap.model_validate_json(observed.to_json()) == observed
            return
        root = self.project(self.fixture_files(f"{self.fixtures}/aliases"))
        result = self.application.generate_map("ruby", root, self.scan_policy())
        source = result.extraction.files[FileId("example.rb")]
        first, second = source.declarations
        original, replacement = first.methods
        assert original.declaration_id != replacement.declaration_id
        early, middle, chain, late, missing = source.callable_aliases
        for item in (early, missing):
            assert item.target.kind is SourceBindingKind.UNRESOLVED
            assert item.target.reason is SourceUnresolvedReason.UNOBSERVED
        assert missing.owner.declaration_id == second.declaration_id
        assert chain.target_reference == middle.name == "example_middle"
        assert middle.target.declaration_id == chain.target.declaration_id == original.declaration_id
        assert late.target.declaration_id == replacement.declaration_id
        assert CodeMap.model_validate_json(result.to_json()) == result

    def test_assignment_origins_across_large_and_small_utf8_records(self, native_source: NativeSource) -> None:
        values = ("example_α", "example_漢" * 10000, "example_β")
        language = native_source.language
        template = self.fixture_source(f"{self.fixtures}/{language}/assignment{native_source.suffix}.template")
        root = self.project(
            {
                native_source.path(f"example_{index}"): template.replace("@INDEX@", str(index)).replace(
                    "@VALUE@", value
                )
                for index, value in enumerate(values)
            }
        )
        result = self.application.generate_map(language, root, self.scan_policy())
        for index, value in enumerate(values):
            source = result.extraction.files[FileId(native_source.path(f"example_{index}"))]
            (item,) = source.declarations[0].properties
            if language != "ruby":
                assert item.name == "example_item"
                assert [origin.line_start for origin in item.origins] == [3 if language == "php" else 2]
                expected = repr(value) if language == "python" else f'"{value}"'
                assert [assigned.expression for assigned in item.assigned_values] == [expected]
                continue
            assert [origin.line_start for origin in item.origins] == [3, 4, 5]
            assert [assigned.expression for assigned in item.assigned_values] == [
                f"'{value}'",
                f"'{value}'",
                "example_other",
            ]
        assert CodeMap.model_validate_json(result.to_json()) == result

    def test_java_calls_belong_only_to_the_nearest_method_or_lambda_in_source_order(self, native_language: str) -> None:
        if native_language != "java":
            root = self.repository / "tests/fixtures/call_occurrences" / native_language
            result = self.application.generate_map(native_language, root, self.scan_policy())
            ((source, owner),) = [
                (source, item)
                for source in result.extraction.files.values()
                for item in source.canonical_callables()
                if item.name.lower().replace("_", "") == "examplemixedcaller"
            ]
            assert [
                (call.ordinal, call.target_name.lower().replace("_", ""))
                for call in source.calls
                if call.source_callable_id == owner.declaration_id
            ] == [(1, "exampleouter"), (2, "exampleinner"), (3, "examplevalue")]
            assert CodeMap.model_validate_json(result.to_json()) == result
            return
        root = self.project(self.fixture_files(f"{self.fixtures}/calls"))
        result = self.application.generate_map("java", root, self.scan_policy())
        source = result.extraction.files[FileId("ExampleOuter.java")]
        assert len(source.calls) == 6
        for name, targets in (
            ("exampleRun", ("exampleOuter", "exampleInner", "ExampleBase", "exampleAfter")),
            ("exampleTask", ("exampleInside",)),
            ("exampleOverride", ("exampleNested",)),
        ):
            (owner,) = [item for item in source.canonical_callables() if item.name == name]
            assert [
                (call.ordinal, call.target_name)
                for call in source.calls
                if call.source_callable_id == owner.declaration_id
            ] == list(enumerate(targets, start=1))
        assert CodeMap.model_validate_json(result.to_json()) == result

    def test_changing_one_public_field_set_does_not_change_sibling_serialization(self, native_language: str) -> None:
        root = self.repository / "tests/fixtures/code_map_reuse/identities" / native_language
        result = self.application.generate_map(native_language, root, self.scan_policy())
        first, second = next(iter(result.extraction.files.values())).canonical_callables()
        before = second.model_dump_json(exclude_unset=True)
        first.model_fields_set.remove("name")
        assert "name" not in first.model_dump(exclude_unset=True)
        assert "name" in second.model_fields_set
        assert second.model_dump_json(exclude_unset=True) == before
        assert first.name == "example_first" and second.name == "example_second"
