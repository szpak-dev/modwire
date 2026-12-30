import pytest

from modwire.application import CapabilityStatus, SourceResolvedTarget, SourceTypeKind, SourceWildcardBoundKind

from ..base import TypeEvidenceCase
from ..examples import ExampleMaps


class TestResolution(TypeEvidenceCase):
    def test_java_import_and_qualified_reference_share_only_the_proven_identity(
        self, native_language: str, examples: ExampleMaps
    ) -> None:
        if native_language != "java":
            examples.assert_provider(native_language)
            return
        provider = examples.source("java", "example/provider/ExampleBox.java").declarations[0]
        consumer = examples.source("java", "example/consumer/ExampleConsumer.java").declarations[0]
        for field, spelling in (("exampleShort", "ExampleBox"), ("exampleQualified", "example.provider.ExampleBox")):
            root = examples.java_field(field)
            assert root.form.kind is SourceTypeKind.NAMED and root.form.name == spelling
            assert root.form.target == SourceResolvedTarget(declaration_id=provider.declaration_id)
            (argument,) = root.children
            assert argument.form.kind is SourceTypeKind.NAMED and argument.form.name == "ExampleConsumer"
            assert argument.form.target == SourceResolvedTarget(declaration_id=consumer.declaration_id)

    @pytest.mark.parametrize(
        "field,direction",
        (
            ("exampleUpper", SourceWildcardBoundKind.UPPER),
            ("exampleLower", SourceWildcardBoundKind.LOWER),
            ("exampleUnbounded", SourceWildcardBoundKind.UNBOUNDED),
        ),
    )
    def test_wildcard_preserves_direction_and_bound_identity(
        self, native_language: str, examples: ExampleMaps, field: str, direction: SourceWildcardBoundKind
    ) -> None:
        if native_language != "java":
            result = examples.scan(native_language)
            profile = result.producer.extractor
            assert profile.type_forms[SourceTypeKind.WILDCARD] is CapabilityStatus.UNSUPPORTED
            assert profile.wildcard_bounds[direction.value] == "unsupported"
            observations = [
                item.return_type for source in result.extraction.files.values() for item in source.canonical_callables()
            ]
            assert observations
            assert all(SourceTypeKind.WILDCARD not in result.type_kinds(slot) for slot in observations)
            return
        (argument,) = examples.java_field(field).children
        assert argument.form.kind is SourceTypeKind.WILDCARD and argument.form.bound_kind is direction
        if direction is SourceWildcardBoundKind.UNBOUNDED:
            assert argument.children == ()
        else:
            consumer = examples.source("java", "example/consumer/ExampleConsumer.java").declarations[0]
            (bound,) = argument.children
            assert bound.form.kind is SourceTypeKind.NAMED
            assert bound.form.target == SourceResolvedTarget(declaration_id=consumer.declaration_id)

    def test_php_union_sibling_and_fully_qualified_result_share_the_imported_target(
        self, native_language: str, examples: ExampleMaps
    ) -> None:
        if native_language != "php":
            examples.assert_provider(native_language)
            return
        provider = examples.source("php", "ExampleProvider.php").declarations[0]
        choice = examples.php_parameter(2).root
        assert choice.form.kind is SourceTypeKind.UNION
        alias = choice.children[1].form
        result = examples.function("php").return_type.root.form
        assert alias.kind is result.kind is SourceTypeKind.NAMED
        assert alias.name == "ExampleAlias"
        assert result.name == r"\ExampleProvider\ExampleItem"
        assert alias.target == result.target == SourceResolvedTarget(declaration_id=provider.declaration_id)

    def test_ruby_superclass_and_named_type_agree_about_the_local_owner(
        self, native_language: str, examples: ExampleMaps
    ) -> None:
        if native_language != "ruby":
            examples.assert_provider(native_language)
            return
        source = examples.source("ruby", "example_consumer.rb")
        (relation,) = source.declaration_relations
        form = relation.target_type.root.form
        assert form.kind is SourceTypeKind.NAMED and form.name == "ExampleBase"
        assert (
            relation.target == form.target == SourceResolvedTarget(declaration_id=source.declarations[0].declaration_id)
        )
