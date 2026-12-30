from modwire.application import SourceCallResolution, SourceDefaultKind

from ...support.native_source import NativeSource
from ..base_test import ExtractionTestCase


class TestNativeInvariants(ExtractionTestCase):
    fixtures = "tests/fixtures/behavioral/extraction/extractors/02_invariants"

    def test_empty_source_set_yields_an_empty_map(self, native_source: NativeSource) -> None:
        result = self.application.generate_queryable_map(
            native_source.language, native_source.valid.parent, self.configured_scan_policy(("**",), False)
        )
        assert result.source_ids() == ()
        assert result.dependency_edges().count() == 0

    def test_preserves_class_function_and_optional_argument_shapes(self, native_language: str) -> None:
        root = self.repository / self.fixtures / "preserves_class_function_and_optional_argument_shapes"
        result = self.application.generate_queryable_map(native_language, root, self.scan_policy())
        assert result.classes().first().item.name == "ExampleValue"
        if native_language == "java":
            assert not result.functions().all()
        else:
            assert result.functions().first().item.name == "example_function"
        example_method = result.callables().where_equal(lambda item: item.item.name, "example_method").first()
        assert tuple(
            (parameter.default.kind is SourceDefaultKind.AUTHORED) for parameter in example_method.item.parameters
        ) == (native_language != "java",)

    def test_repeated_extraction_is_deterministic(self, native_source: NativeSource) -> None:
        root = native_source.before.parent
        first = self.application.generate_queryable_map(native_source.language, root, self.scan_policy())
        second = self.application.generate_queryable_map(native_source.language, root, self.scan_policy())
        assert first.code_map.to_dict() == second.code_map.to_dict()

    def test_duplicate_callable_names_preserve_exact_call_ownership(self, native_language: str) -> None:
        root = self.repository / self.fixtures / "duplicate_callable_names_preserve_exact_call_ownership"
        result = self.application.generate_queryable_map(native_language, root, self.scan_policy())

        calls = tuple(item.item for item in result.calls().all())
        assert len(calls) == 2
        assert len({item.source_callable_id.canonical() for item in calls}) == 2
        assert all(item.target_callable_id is not None for item in calls)
        assert {item.target_callable_id.canonical() for item in calls if item.target_callable_id is not None} == {
            next(
                item.item.declaration_id.canonical()
                for item in result.callables().all()
                if item.item.name == "example_target"
            )
        }

    def test_ambiguous_callable_target_is_not_silently_overwritten(self, native_language: str) -> None:
        root = self.repository / self.fixtures / "ambiguous_callable_target_is_not_silently_overwritten"
        result = self.application.generate_queryable_map(native_language, root, self.scan_policy())

        call = result.calls().first().item
        assert call.resolution is SourceCallResolution.UNRESOLVED
        assert call.target_callable_id is None
