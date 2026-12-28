import pytest

from modwire.application import (
    SourceCallableTypeParameterMode,
    SourceParameterKind,
    SourceResolvedTarget,
    SourceTypeKind,
    SourceTypeLimitationKind,
    SourceTypeSyntaxKind,
)

from ..base import TypeEvidenceCase
from ..examples import ExampleMaps


class TestSignatures(TypeEvidenceCase):
    @pytest.mark.parametrize("index,path,line", ((0, (), 7), (1, (0,), 8), (2, (0,), 9)))
    def test_php_marks_only_the_authored_callable_leaf(
        self, examples: ExampleMaps, index: int, path: tuple[int, ...], line: int
    ) -> None:
        slot = examples.php_parameter(index)
        (gap,) = slot.limitations
        assert gap.reason is SourceTypeLimitationKind.CALLABLE_SIGNATURE_UNAVAILABLE
        assert gap.node_path == path
        assert gap.syntax.kind is SourceTypeSyntaxKind.OBSERVED and gap.syntax.expression == "callable"
        assert gap.location.start_line == gap.location.end_line == line
        node = slot.root.children[0] if path else slot.root
        assert node.form.kind is SourceTypeKind.NAMED and node.form.name == "callable"
        assert not node.children

    def test_ruby_block_has_no_observed_type_and_no_signature_claim(self, examples: ExampleMaps) -> None:
        source = examples.source("ruby", "example_consumer.rb")
        method = next(item for item in source.declarations[1].methods if item.name == "example_types")
        (block,) = method.parameters
        assert block.kind is SourceParameterKind.BLOCK
        assert block.type.root.form.kind is SourceTypeKind.ABSENT
        assert block.type.root.children == () and block.type.limitations == ()

    def test_unspecified_inputs_differ_from_zero_inputs(self, examples: ExampleMaps) -> None:
        parameters = examples.function("python").parameters
        empty, unspecified = (parameter.type.root for parameter in parameters[1:3])
        assert empty.form.kind is unspecified.form.kind is SourceTypeKind.CALLABLE
        assert empty.form.parameter_mode is SourceCallableTypeParameterMode.ORDERED
        assert unspecified.form.parameter_mode is SourceCallableTypeParameterMode.UNSPECIFIED
        assert empty.form.parameter_metadata == unspecified.form.parameter_metadata == ()
        assert empty.children == unspecified.children and len(empty.children) == 1

    @pytest.mark.parametrize(
        "language,extension",
        (("python", "py"), ("typescript", "ts")),
    )
    def test_ordered_signature_preserves_input_order_and_final_result(
        self, examples: ExampleMaps, language: str, extension: str
    ) -> None:
        function = examples.function(language)
        slot = function.parameters[0].type
        form = slot.root.form
        assert form.kind is SourceTypeKind.CALLABLE and form.parameter_mode is SourceCallableTypeParameterMode.ORDERED
        assert tuple(item.kind for item in form.parameter_metadata) == (SourceParameterKind.POSITIONAL_ONLY,) * 2
        provider = examples.source(language, f"example_provider.{extension}").declarations[0]
        local = examples.source(language, f"example_consumer.{extension}").declarations[0]
        assert len(slot.root.children) == 3 and not slot.limitations
        for node, name, declaration in zip(
            slot.root.children,
            ("ExampleAlias", "ExampleResult", "ExampleAlias"),
            (provider, local, provider),
            strict=True,
        ):
            assert node.form.kind is SourceTypeKind.NAMED and node.form.name == name
            assert node.form.target == SourceResolvedTarget(declaration_id=declaration.declaration_id)
