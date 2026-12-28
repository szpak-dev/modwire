import pytest

from modwire.application import SourceBindingKind, SourceResolvedTarget, SourceTypeKind, SourceUnresolvedReason

from ..base import TypeEvidenceCase
from ..examples import ExampleMaps


class TestShadowing(TypeEvidenceCase):
    @pytest.mark.parametrize(
        "language,path", (("python", "example_consumer.py"), ("typescript", "example_consumer.ts"))
    )
    def test_type_parameter_hides_import_in_its_own_scope(
        self, examples: ExampleMaps, language: str, path: str
    ) -> None:
        source = examples.source(language, path)
        function = next(item for item in source.functions if item.name == "example_shadow")
        for slot in (function.parameters[0].type, function.return_type):
            form = slot.root.form
            assert form.kind is SourceTypeKind.NAMED and form.name == "ExampleAlias"
            assert form.target.kind is SourceBindingKind.UNRESOLVED
            assert form.target.reason is SourceUnresolvedReason.UNOBSERVED

    def test_local_callable_namesake_does_not_invent_a_signature(self, examples: ExampleMaps) -> None:
        source = examples.source("python", "example_shadow.py")
        form = source.functions[0].return_type.root.form
        assert form.kind is SourceTypeKind.NAMED and form.name == "Callable"
        assert form.target == SourceResolvedTarget(declaration_id=source.declarations[0].declaration_id)

    def test_method_type_parameter_hides_java_import(self, examples: ExampleMaps) -> None:
        source = examples.source("java", "example/consumer/ExampleConsumer.java")
        method = next(item for item in source.declarations[0].methods if item.name == "exampleShadow")
        for slot in (method.parameters[0].type, method.return_type):
            form = slot.root.form
            assert form.kind is SourceTypeKind.NAMED and form.name == "ExampleBox"
            assert form.target.kind is SourceBindingKind.UNRESOLVED
            assert form.target.reason is SourceUnresolvedReason.UNOBSERVED

    def test_competing_wildcard_imports_do_not_select_a_namesake(self, examples: ExampleMaps) -> None:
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
        self, examples: ExampleMaps, field: str, name: str
    ) -> None:
        root = examples.java_field(field)
        (argument,) = root.children
        for node, spelling in ((root, name), (argument, "String")):
            assert node.form.kind is SourceTypeKind.NAMED and node.form.name == spelling
            assert node.form.target.kind is SourceBindingKind.UNRESOLVED
            assert node.form.target.reason is SourceUnresolvedReason.EXTERNAL
