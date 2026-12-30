import shutil

from modwire.application import CodeMap, SourceParameterKind, SourceTypeSyntaxKind

from ...support.native_source import NativeSource
from ..base_test import CliTestCase


class TestSourceSerialization(CliTestCase):
    def test_repeated_scans_preserve_per_file_identities_and_public_json(self, native_source: NativeSource) -> None:
        root = self.repository / "tests/fixtures/structural_fidelity" / native_source.language / "src"
        fixtures = sorted(root.glob(f"*{native_source.suffix}"))
        assert fixtures
        names = (native_source.path("example_first"), native_source.path("example_second"))
        for source in fixtures:
            for name in names:
                shutil.copyfile(source, self.workspace / name)
            first = self.application.generate_map(native_source.language, self.workspace, self.scan_policy())
            repeated = self.application.generate_map(native_source.language, self.workspace, self.scan_policy())
            assert tuple(first.extraction.files) == names
            for name, facts in first.extraction.files.items():
                assert str(facts.file_id) == name
                assert all(str(item.declaration_id.source_id) == name for item in facts.declarations)
                assert repeated.extraction.files[name].model_dump_json() == facts.model_dump_json()
            assert CodeMap.model_validate_json(first.model_dump_json()) == first

    def test_nested_unsupported_types_keep_evidence_paths_and_order(self, native_language: str) -> None:
        if native_language != "python":
            root = self.repository / "tests/fixtures/type_evidence" / native_language
            result = self.application.generate_map(native_language, root, self.scan_policy())
            slots = [
                parameter.type
                for source in result.extraction.files.values()
                for item in source.canonical_callables()
                for parameter in item.parameters
            ]
            assert slots
            assert [gap.node_path for slot in slots for gap in slot.limitations] == (
                [(), (0,), (0,)] if native_language == "php" else []
            )
            if native_language == "ruby":
                assert all(slot.root.form.kind.value == "absent" for slot in slots)
            assert CodeMap.model_validate_json(result.to_json()) == result
            return
        self.write_files(
            self.fixture_files(
                "behavioral/cli/pipeline/05_indexed_writer/nested_unsupported_types_keep_evidence_paths_and_order"
            )
        )
        source = self.application.generate_map("python", str(self.workspace), self.scan_policy()).extraction.files[
            "example.py"
        ]
        value, callback = source.functions[0].parameters
        assert value.kind is not SourceParameterKind.UNSUPPORTED
        assert callback.kind is not SourceParameterKind.UNSUPPORTED
        assert [item.node_path for item in value.type.limitations] == [(0, 1, 0)]
        assert [item.node_path for item in callback.type.limitations] == [(0,), (0, 1, 0)]
        syntax = []
        for item in callback.type.limitations:
            assert item.syntax.kind is SourceTypeSyntaxKind.OBSERVED
            syntax.append(item.syntax.expression)
        assert syntax == ["tuple[int, Literal['b']]", "'b'"]
