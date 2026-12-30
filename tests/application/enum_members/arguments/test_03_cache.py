from modwire.application import (
    CacheStage,
    CapabilityStatus,
    CodeMap,
    ModwireApplication,
    SourceTypeKind,
    SourceTypeLimitationKind,
    SourceTypeSyntaxKind,
)

from .base import EnumArgumentCase


class TestCache(EnumArgumentCase):
    def test_reopened_cache_and_json_preserve_order_repetition_and_localized_gaps(self, native_language: str) -> None:
        language = native_language
        root = (
            self.fixture_root(language)
            if language in ("python", "typescript")
            else self.repository / "tests/fixtures/tuple_enum" / language
        )
        cache = self.cache_options("example-member-arguments")
        expected = self.application.generate_map(language, root, self.scan_policy())
        cold = self.application.generate_map_cached(language, root, self.scan_policy(), cache)
        warm = ModwireApplication.create().generate_map_cached_with_diagnostics(
            language, root, self.scan_policy(), cache
        )
        restored = CodeMap.model_validate_json(warm.value.to_json())
        assert warm.outcome(CacheStage.CODE_MAP).hits == 1
        assert restored == warm.value == cold == expected

        if language in ("php", "java", "ruby"):
            assert restored.producer.extractor.type_forms[SourceTypeKind.ENUM_MEMBER] is CapabilityStatus.UNSUPPORTED
            fields = [
                prop
                for source in restored.extraction.files.values()
                for owner in source.declarations
                for prop in owner.properties
            ]
            assert fields
            assert all(prop.type.root.form.kind is not SourceTypeKind.ENUM_MEMBER for prop in fields)
            return
        first = self.member(restored, "ExampleFirst", "EXAMPLE_START")
        second = self.member(restored, "ExampleSecond", "EXAMPLE_START")
        end = self.member(restored, "ExampleFirst", "EXAMPLE_END")
        single = self.property_type(restored, "example_single")
        if language == "python":
            assert single.root.form.kind is SourceTypeKind.NAMED and single.root.form.name == "ExampleLiteral"
            (leaf,) = single.root.children
        else:
            leaf = single.root
        assert leaf.form == end and leaf.children == () and single.limitations == ()
        many = self.property_type(restored, "example_many")
        assert [child.form for child in many.root.children] == [second, first, second]
        assert many.limitations == ()
        partial = self.property_type(restored, "example_partial")
        (group,) = partial.root.children
        left, gap, right = group.children
        assert (left.form, gap.form.kind, right.form) == (end, SourceTypeKind.UNSUPPORTED, second)
        (limitation,) = partial.limitations
        assert limitation.node_path == (0, 1)
        assert limitation.reason is SourceTypeLimitationKind.UNSUPPORTED_SYNTAX
        assert limitation.syntax.kind is SourceTypeSyntaxKind.OBSERVED
        assert limitation.syntax.expression == "ExampleFirst.EXAMPLE_MISSING"

    def test_cache_edit_rebinds_surviving_member_and_localizes_removed_member(self, argument_map: CodeMap) -> None:
        language = argument_map.producer.extractor.language
        if language not in ("python", "typescript"):
            self.assert_unsupported_arguments(argument_map)
            return
        root = self.project(self.fixture_files(f"enum_type_arguments/{language}"))
        name = "example.py" if language == "python" else "example.ts"
        cache = self.cache_options("example-edited-members")
        original = self.application.generate_map_cached(language, root, self.scan_policy(), cache)
        previous = self.member(original, "ExampleFirst", "EXAMPLE_END")
        path = root / name
        path.write_text(
            self.fixture_source(f"behavioral/application/21_enum_type_arguments/removed/{name}"), encoding="utf-8"
        )
        edited = ModwireApplication.create().generate_map_cached(language, root, self.scan_policy(), cache)
        after = self.property_type(edited, "example_single")
        missing = after.root.children[0] if language == "python" else after.root
        assert missing.form.kind is SourceTypeKind.UNSUPPORTED
        assert [item.node_path for item in after.limitations] == ([(0,)] if language == "python" else [()])
        surviving = self.property_type(edited, "example_many").root.children[1].form
        assert surviving == self.member(edited, "ExampleFirst", "EXAMPLE_START")
        assert surviving.owner_declaration_id.content_digest != previous.owner_declaration_id.content_digest
