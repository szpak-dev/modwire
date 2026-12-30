import pytest

from modwire.application import SourceBindingKind, SourceResolvedTarget, SourceTypeKind, SourceUnresolvedReason

from ..base import TypeEvidenceCase
from ..examples import ExampleMaps


class TestShadowing(TypeEvidenceCase):
    @pytest.mark.parametrize(
        "language,path,spelling",
        (
            ("python", "example_consumer.py", "ExampleAlias"),
            ("typescript", "example_consumer.ts", "ExampleAlias"),
            ("java", "example/consumer/ExampleConsumer.java", "ExampleBox"),
            ("php", "ExampleConsumer.php", ""),
            ("ruby", "example_consumer.rb", ""),
        ),
    )
    def test_type_parameter_hides_import_in_its_own_scope(
        self, examples: ExampleMaps, language: str, path: str, spelling: str
    ) -> None:
        source = examples.source(language, path)
        callables = source.canonical_callables()
        if language in ("php", "ruby"):
            assert callables
            assert not any(item.type_parameters for item in callables)
            assert not any(item.type_parameters for item in source.declarations)
            return
        name = "exampleShadow" if language == "java" else "example_shadow"
        function = next(item for item in callables if item.name == name)
        for slot in (function.parameters[0].type, function.return_type):
            form = slot.root.form
            assert form.kind is SourceTypeKind.NAMED and form.name == spelling
            assert form.target.kind is SourceBindingKind.UNRESOLVED
            assert form.target.reason is SourceUnresolvedReason.UNOBSERVED

    def test_local_callable_namesake_does_not_invent_a_signature(
        self, native_language: str, examples: ExampleMaps
    ) -> None:
        if native_language != "python":
            self.assert_local_and_external(examples, native_language)
            return
        source = examples.source("python", "example_shadow.py")
        form = source.functions[0].return_type.root.form
        assert form.kind is SourceTypeKind.NAMED and form.name == "Callable"
        assert form.target == SourceResolvedTarget(declaration_id=source.declarations[0].declaration_id)

    def test_competing_wildcard_imports_do_not_select_a_namesake(
        self, native_language: str, examples: ExampleMaps
    ) -> None:
        if native_language != "java":
            self.assert_local_and_external(examples, native_language)
            return
        source = examples.source("java", "example/consumer/ExampleAmbiguous.java")
        root = source.declarations[0].properties[0].type.root
        assert root.form.kind is SourceTypeKind.NAMED and root.form.name == "ExampleBox"
        assert root.form.target.kind is SourceBindingKind.UNRESOLVED
        (child,) = root.children
        assert child.form.kind is SourceTypeKind.NAMED
        assert child.form.target == SourceResolvedTarget(declaration_id=source.declarations[0].declaration_id)

    @pytest.mark.parametrize(
        "field,name", (("exampleExternal", "List"), ("exampleExternalQualified", "java.util.List"))
    )
    def test_external_library_spelling_is_not_proof_of_identity(
        self, native_language: str, examples: ExampleMaps, field: str, name: str
    ) -> None:
        if native_language != "java":
            self.assert_local_and_external(examples, native_language)
            return
        root = examples.java_field(field)
        (argument,) = root.children
        for node, spelling in ((root, name), (argument, "String")):
            assert node.form.kind is SourceTypeKind.NAMED and node.form.name == spelling
            assert node.form.target.kind is SourceBindingKind.UNRESOLVED
            assert node.form.target.reason is SourceUnresolvedReason.EXTERNAL

    def assert_local_and_external(self, examples: ExampleMaps, native_language: str) -> None:
        source = examples.consumer(native_language)
        name = "example_void" if native_language == "ruby" else "example_named"
        slot = next(item.return_type for item in source.canonical_callables() if item.name == name)
        if native_language == "ruby":
            assert slot.root.form.kind is SourceTypeKind.ABSENT
        else:
            assert slot.root.form.kind is SourceTypeKind.NAMED
            assert slot.root.form.target.kind is SourceBindingKind.UNRESOLVED
        examples.assert_provider(native_language)
