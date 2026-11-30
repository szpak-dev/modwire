import json
import sys
from io import StringIO

import pytest
from pydantic import JsonValue, TypeAdapter

from modwire.application import FileId, ImportIdentity, SourceFile, SourceParameterKind, SourceTypeSyntaxKind

from ..base_test import CliTestCase


class TestIndexedSourceWriter(CliTestCase):
    @pytest.mark.parametrize("fixture", ("example.py", "receiver_context.py"))
    def test_indexed_transport_preserves_public_json_and_resets_between_files(
        self, fixture: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        path = self.repository / "tests/fixtures/structural_fidelity/python/src" / fixture
        content = path.read_text()
        expected: dict[str, SourceFile] = {}
        for name in ("first.py", "second.py"):
            target = self.workspace / name
            target.write_text(content)
            facts = self.application.extraction.parse_source(
                "python", content, str(target), str(self.workspace), FileId(name)
            )
            expected[name] = SourceFile.model_validate(
                {**facts.model_dump(), "file_id": FileId(name), "import_identity": ImportIdentity(name[:-3])}
            )
        monkeypatch.setattr(sys, "argv", ["extractor", "--batch", str(self.workspace)])
        adapter = TypeAdapter(dict[str, JsonValue])
        for _ in range(2):
            monkeypatch.setattr(
                sys, "stdin", StringIO(json.dumps({name: str(self.workspace / name) for name in expected}))
            )
            assert self.application.run_extractor("python") == 0
            lines = capsys.readouterr().out.splitlines()
            assert len(lines) == 2
            for line, name in zip(lines, expected, strict=True):
                record = adapter.validate_json(line)
                assert record["source_id"] == name
                assert record["identities"]
                assert record["types"]
                assert len(line.encode()) < len(expected[name].model_dump_json().encode())
        request = self.application.extraction.request("python", str(self.workspace))
        actual = self.application.cli.extract(request, self.scan_policy())
        for name, source in expected.items():
            assert actual.files[name].model_dump_json() == source.model_dump_json()

    def test_nested_unsupported_types_keep_evidence_paths_and_order(self) -> None:
        self.write_files(
            {
                "example.py": (
                    "from typing import Callable, Literal\n"
                    "def example(value: list[dict[str, Literal['a']]], "
                    "callback: Callable[tuple[int, Literal['b']], str]):\n"
                    "    pass\n"
                )
            }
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
