import pytest

from modwire.application import (
    CapabilityStatus,
    SourceBindingKind,
    SourceCallableKind,
    SourceSignatureKind,
    SourceTypeKind,
    SourceTypeLimitationKind,
)

from ..base import TypeEvidenceCase
from ..examples import ExampleMaps


class TestReturnDeclarations(TypeEvidenceCase):
    @pytest.mark.parametrize(
        "language,path,name,spelling",
        (
            ("python", "example_consumer.py", "example_named", "NoneType"),
            ("typescript", "example_consumer.ts", "example_named", "Void"),
            ("typescript", "example_consumer.ts", "example_never", "never"),
            ("java", "example/consumer/ExampleConsumer.java", "example_named", "Void"),
            ("java", "example/consumer/ExampleConsumer.java", "example_qualified", "java.lang.Void"),
            ("php", "ExampleConsumer.php", "example_named", r"\Example\Void"),
            ("php", "ExampleConsumer.php", "example_never", "never"),
            ("ruby", "example_consumer.rb", "example_void", ""),
        ),
    )
    def test_unresolved_names_keep_their_spelling_and_binding(
        self, examples: ExampleMaps, language: str, path: str, name: str, spelling: str
    ) -> None:
        source = examples.source(language, path)
        slot = next(item.return_type for item in source.canonical_callables() if item.name == name)
        form = slot.root.form
        if language == "ruby":
            assert form.kind is SourceTypeKind.ABSENT
            assert examples.scan(language).type_reference_names(slot) == ()
            return
        assert form.kind is SourceTypeKind.NAMED and form.name == spelling
        assert form.target.kind is SourceBindingKind.UNRESOLVED
        assert examples.scan(language).type_reference_names(slot) == (spelling,)

    @pytest.mark.parametrize(
        "language,path,name",
        (
            ("python", "example_consumer.py", "example_missing"),
            ("typescript", "example_consumer.ts", "example_missing"),
            ("php", "ExampleConsumer.php", "example_missing"),
            ("java", "example/consumer/ExampleConsumer.java", "constructor"),
            ("ruby", "example_consumer.rb", "example_void"),
            ("ruby", "example_consumer.rb", "example_empty"),
        ),
    )
    def test_missing_result_declaration_stays_absent(
        self, examples: ExampleMaps, language: str, path: str, name: str
    ) -> None:
        source = examples.source(language, path)
        if language == "java":
            (constructor,) = [
                item for item in source.canonical_callables() if item.kind is SourceCallableKind.CONSTRUCTOR
            ]
            assert constructor.name == name
            slot = constructor.return_type
        else:
            slot = next(item.return_type for item in source.canonical_callables() if item.name == name)
        assert slot.root.form.kind is SourceTypeKind.ABSENT
        assert slot.root.children == () and slot.limitations == ()

    @pytest.mark.parametrize(
        "language,path,spelling",
        (
            ("python", "example_consumer.py", "None"),
            ("typescript", "example_consumer.ts", "void"),
            ("java", "example/consumer/ExampleConsumer.java", "void"),
            ("ruby", "example_consumer.rb", ""),
            ("php", "ExampleConsumer.php", "VoId"),
        ),
    )
    def test_only_the_callback_result_gets_no_result_semantics(
        self, examples: ExampleMaps, language: str, path: str, spelling: str
    ) -> None:
        code_map = examples.scan(language)
        source = examples.source(language, path)
        if language in ("java", "php", "ruby"):
            assert code_map.producer.extractor.type_forms[SourceTypeKind.CALLABLE] is CapabilityStatus.UNSUPPORTED
            callables = source.canonical_callables()
            name = "example_void" if language == "ruby" else "example_explicit"
            result = next(item.return_type for item in callables if item.name == name)
            assert result.root.form.kind is (SourceTypeKind.ABSENT if language == "ruby" else SourceTypeKind.NO_RESULT)
            parameters = [parameter for item in callables for parameter in item.parameters]
            assert parameters
            assert all(SourceTypeKind.NO_RESULT not in code_map.type_kinds(parameter.type) for parameter in parameters)
            return
        functions = {item.name: item for item in source.functions}
        argument, callback = functions["example_explicit"].parameters
        assert code_map.type_tokens(argument.type) == (f"named:{spelling}",)
        assert code_map.type_tokens(callback.type) == ("callable", f"named:{spelling}", "no_result")
        assert code_map.nested_type_reference_names(callback.type) == (spelling,)
        union = functions["example_union"].return_type
        assert code_map.type_tokens(union) == ("union", "named:ExampleResult", f"named:{spelling}")

    def test_typescript_keeps_non_call_signatures_properties_and_arguments_in_value_context(
        self, native_language: str, examples: ExampleMaps
    ) -> None:
        if native_language != "typescript":
            examples.assert_return_context(native_language)
            return
        source = examples.source("typescript", "example_consumer.ts")
        signatures = {s.kind: s.return_type for item in source.declarations for s in item.signatures}
        assert signatures[SourceSignatureKind.CALL].root.form.kind is SourceTypeKind.NO_RESULT
        owner = next(item for item in source.declarations if item.name == "ExampleAccess")
        assert owner.methods[0].return_type.root.form.kind is SourceTypeKind.NO_RESULT
        for slot in (
            signatures[SourceSignatureKind.CONSTRUCT],
            signatures[SourceSignatureKind.INDEX],
            owner.properties[0].type,
        ):
            assert slot.root.form.kind is SourceTypeKind.NAMED and slot.root.form.name == "void"
        generic = next(item.return_type for item in source.functions if item.name == "example_generic")
        assert examples.scan("typescript").type_tokens(generic) == ("named:Promise", "named:void")

    def test_explicit_result_preserves_the_limitation_on_the_callback_input(
        self, native_language: str, examples: ExampleMaps
    ) -> None:
        if native_language != "python":
            examples.assert_return_context(native_language)
            return
        source = examples.source("python", "example_consumer.py")
        function = next(item for item in source.functions if item.name == "example_limited")
        slot = function.parameters[0].type
        (gap,) = slot.limitations
        assert gap.node_path == (0,) and gap.reason is SourceTypeLimitationKind.UNSUPPORTED_SYNTAX
        assert gap.syntax.expression == "example_type()"
        assert gap.location.start_line == function.line_start
        assert slot.root.children[-1].form.kind is SourceTypeKind.NO_RESULT

    def test_quoted_callable_result_with_unspecified_inputs(self, native_language: str, examples: ExampleMaps) -> None:
        if native_language != "python":
            examples.assert_return_context(native_language)
            return
        source = examples.source("python", "example_consumer.py")
        function = next(item for item in source.functions if item.name == "example_quoted")
        assert examples.scan("python").type_tokens(function.parameters[0].type) == ("callable", "no_result")
        assert function.return_type.root.form.kind is SourceTypeKind.NO_RESULT

    def test_java_value_return_keeps_its_declaration_target(self, native_language: str, examples: ExampleMaps) -> None:
        if native_language != "java":
            examples.assert_return_context(native_language)
            return
        owner = examples.source("java", "example/consumer/ExampleConsumer.java").declarations[0]
        form = next(method.return_type.root.form for method in owner.methods if method.name == "example_value")
        assert form.kind is SourceTypeKind.NAMED and form.target.kind is SourceBindingKind.RESOLVED
        assert form.target.declaration_id == owner.declaration_id

    @pytest.mark.parametrize(
        "language,path",
        (
            ("python", "example_consumer.py"),
            ("typescript", "example_consumer.ts"),
            ("java", "example/consumer/ExampleConsumer.java"),
            ("php", "ExampleConsumer.php"),
            ("ruby", "example_consumer.rb"),
        ),
    )
    def test_explicit_result_is_a_leaf_in_its_original_source_capture(
        self, examples: ExampleMaps, language: str, path: str
    ) -> None:
        code_map = examples.scan(language)
        source = examples.source(language, path)
        name = "example_void" if language == "ruby" else "example_explicit"
        item = next(item for item in source.canonical_callables() if item.name == name)
        artifact = next(entry for entry in code_map.extraction.manifest.sources if entry.relative_path == path)
        assert item.declaration_id.source_id == item.source_id == artifact.source_id
        assert item.declaration_id.content_digest == artifact.content_digest
        slot = item.return_type
        if language == "ruby":
            assert code_map.producer.extractor.type_forms[SourceTypeKind.NO_RESULT] is CapabilityStatus.UNSUPPORTED
            assert slot.root.form.kind is SourceTypeKind.ABSENT
            assert slot.root.children == ()
            assert code_map.type_reference_names(slot) == ()
            assert "no_result" not in code_map.type_tokens(slot)
            return
        assert code_map.type_kinds(slot) == (SourceTypeKind.NO_RESULT,)
        assert code_map.type_tokens(slot) == ("no_result",)
        assert code_map.type_reference_names(slot) == ()
        assert slot.root.children == () and slot.limitations == ()
