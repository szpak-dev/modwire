import shutil

import pytest

from modwire.application import CodeMap, SourceParameterKind, SourceTypeSyntaxKind

from ..base_test import CliTestCase


class TestSourceSerialization(CliTestCase):
    @pytest.mark.parametrize("fixture", ("example.py", "receiver_context.py"))
    def test_repeated_scans_preserve_per_file_identities_and_public_json(self, fixture: str) -> None:
        source = self.repository / "tests/fixtures/structural_fidelity/python/src" / fixture
        for name in ("example_first.py", "example_second.py"):
            shutil.copyfile(source, self.workspace / name)

        first = self.application.generate_map("python", str(self.workspace), self.scan_policy())
        repeated = self.application.generate_map("python", str(self.workspace), self.scan_policy())

        assert tuple(first.extraction.files) == ("example_first.py", "example_second.py")
        for name, facts in first.extraction.files.items():
            assert str(facts.file_id) == name
            assert all(str(item.declaration_id.source_id) == name for item in facts.declarations)
            assert repeated.extraction.files[name].model_dump_json() == facts.model_dump_json()
        assert CodeMap.model_validate_json(first.model_dump_json()) == first

    def test_nested_unsupported_types_keep_evidence_paths_and_order(self) -> None:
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
