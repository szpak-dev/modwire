from modwire.application import (
    CapabilityStatus,
    CodeMap,
    SourceTupleElementMode,
    SourceTypeKind,
    SourceTypeSyntaxKind,
)

from .base import TupleEnumCase


class TestTupleModes(TupleEnumCase):
    def test_empty_fixed_repeated_and_nested_tuples_keep_distinct_modes(self, native_language: str) -> None:
        language = native_language
        code_map = self.example_map(language)
        if language in ("java", "php", "ruby"):
            assert code_map.extraction.files
            profile = code_map.producer.extractor
            assert profile.type_forms[SourceTypeKind.TUPLE] is CapabilityStatus.UNSUPPORTED
            assert profile.tuple_element_modes == {"fixed": "unsupported", "repeated": "unsupported"}
            assert all(
                prop.type.root.form.kind is not SourceTypeKind.TUPLE
                for source in code_map.extraction.files.values()
                for owner in source.declarations
                for prop in owner.properties
            )
            return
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

    def test_python_repeated_tuple_keeps_alias_and_unsupported_child_evidence(self, native_enum: CodeMap) -> None:
        if native_enum.producer.extractor.language != "python":
            self.assert_tuple_boundary(native_enum)
            return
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

    def test_typescript_arrays_remain_distinct_from_repeated_tuples(self, native_enum: CodeMap) -> None:
        if native_enum.producer.extractor.language != "typescript":
            self.assert_tuple_boundary(native_enum)
            return
        parameters = self.example_map("typescript").extraction.files["example.ts"].functions[0].parameters
        assert parameters[-1].type.root.form.kind is SourceTypeKind.ARRAY
        assert parameters[2].type.root.form.kind is SourceTypeKind.TUPLE
        assert parameters[-1].type.root.children == parameters[2].type.root.children
