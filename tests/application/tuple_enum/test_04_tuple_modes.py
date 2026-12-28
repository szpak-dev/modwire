import pytest

from modwire.application import (
    SourceTupleElementMode,
    SourceTypeKind,
    SourceTypeSyntaxKind,
)

from .base import TupleEnumCase


class TestTupleModes(TupleEnumCase):
    @pytest.mark.parametrize("language", ("python", "typescript"))
    def test_empty_fixed_repeated_and_nested_tuples_keep_distinct_modes(self, language: str) -> None:
        code_map = self.example_map(language)
        parameters = (
            code_map.extraction.files["example.py" if language == "python" else "example.ts"].functions[0].parameters
        )
        empty, fixed, repeated, nested = (item.type.root for item in parameters[:4])
        for node, mode, count in (
            (empty, SourceTupleElementMode.FIXED, 0),
            (fixed, SourceTupleElementMode.FIXED, 2),
            (repeated, SourceTupleElementMode.REPEATED, 1),
            (nested, SourceTupleElementMode.FIXED, 2),
            (nested.children[0], SourceTupleElementMode.REPEATED, 1),
            (nested.children[1], SourceTupleElementMode.FIXED, 2),
        ):
            assert node.form.kind is SourceTypeKind.TUPLE
            assert node.form.element_mode is mode
            assert len(node.children) == count
        assert fixed.children[0] == repeated.children[0]

    def test_python_repeated_tuple_keeps_alias_and_unsupported_child_evidence(self) -> None:
        parameters = self.example_map("python").extraction.files["example.py"].functions[0].parameters
        alias, unsupported = (item.type for item in parameters[-2:])
        assert alias.root.form.kind is SourceTypeKind.TUPLE
        assert alias.root.form.element_mode is SourceTupleElementMode.REPEATED
        assert alias.root.children[0].form.kind is SourceTypeKind.NAMED
        assert alias.root.children[0].form.name == "str"
        assert unsupported.root.form.kind is SourceTypeKind.TUPLE
        assert unsupported.root.form.element_mode is SourceTupleElementMode.REPEATED
        assert unsupported.root.children[0].form.kind is SourceTypeKind.NAMED
        assert unsupported.root.children[0].form.name == "Literal"
        assert unsupported.root.children[0].children[0].form.kind is SourceTypeKind.UNSUPPORTED
        assert tuple(item.node_path for item in unsupported.limitations) == ((0, 0),)
        assert unsupported.limitations[0].syntax.kind is SourceTypeSyntaxKind.OBSERVED
        assert unsupported.limitations[0].syntax.expression == "'example'"

    def test_typescript_arrays_remain_distinct_from_repeated_tuples(self) -> None:
        parameters = self.example_map("typescript").extraction.files["example.ts"].functions[0].parameters
        assert parameters[-1].type.root.form.kind is SourceTypeKind.ARRAY
        assert parameters[2].type.root.form.kind is SourceTypeKind.TUPLE
        assert parameters[-1].type.root.children == parameters[2].type.root.children
