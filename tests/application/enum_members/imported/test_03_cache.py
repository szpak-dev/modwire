from pathlib import Path

import pytest

from modwire.application import (
    CacheStage,
    CodeMap,
    FileId,
    ModwireApplication,
    SourceImportedMemberTypeForm,
    SourceParseError,
    SourceTypeKind,
)

from .base import ImportedMemberCase


class TestCache(ImportedMemberCase):
    def test_equal_import_positions_are_local_to_each_file_and_respect_exclusions(
        self, imported_control: CodeMap
    ) -> None:
        if imported_control.producer.extractor.language != "python":
            self.assert_no_imported_evidence(imported_control)
            return
        root = self.project(
            {
                "example_provider.py": self.source("providers/enum"),
                "example_other.py": self.source("providers/enum"),
                "example_consumer.py": self.source("external/example_consumer"),
                "example_second.py": self.source("consumers/second"),
            }
        )
        cache = self.cache_options("example-member-visibility")
        full = self.application.generate_map_cached("python", root, self.scan_policy(), cache)
        policy = self.configured_scan_policy(("example_provider.py",), False)
        limited = self.application.generate_map_cached("python", root, policy, cache)
        assert FileId("example_provider.py") not in limited.extraction.files
        for index, name in enumerate(("EXAMPLE_FIRST", "EXAMPLE_LAST")):
            assert self.observed(full).root.children[index].form == self.member(full, "example_provider.py", name)
            assert self.observed(limited).root.children[index].form == SourceImportedMemberTypeForm(
                kind=SourceTypeKind.IMPORTED_MEMBER, import_index=0, owner_name="ExampleMode", member_name=name
            )
            for result in (full, limited):
                second = result.extraction.files[FileId("example_second.py")].declarations[0].properties[0].type
                assert second.root.children[index].form == self.member(result, "example_other.py", name)
        assert ModwireApplication.create().generate_map_cached("python", root, self.scan_policy(), cache) == full

    def test_provider_only_edits_recover_from_a_failed_scan_and_rebind_unchanged_consumer(
        self, imported_control: CodeMap
    ) -> None:
        if imported_control.producer.extractor.language != "python":
            self.assert_no_imported_evidence(imported_control)
            return
        root = self.project(
            {
                "example_provider.py": self.source("providers/enum"),
                "example_consumer.py": self.source("external/example_consumer"),
            }
        )
        cache = self.cache_options("example-member-provider")
        original = self.application.generate_map_cached("python", root, self.scan_policy(), cache)
        provider = root / "example_provider.py"
        provider.write_text(self.source("providers/broken"), encoding="utf-8")
        with pytest.raises(SourceParseError) as error:
            self.application.generate_map_cached("python", root, self.scan_policy(), cache)
        assert Path(error.value.path).name == provider.name

        provider.write_text(self.source("providers/removed"), encoding="utf-8")
        edited = ModwireApplication.create().generate_map_cached("python", root, self.scan_policy(), cache)
        assert edited == self.application.generate_map("python", root, self.scan_policy())
        first, missing = self.observed(edited).root.children
        assert first.form == self.member(edited, provider.name, "EXAMPLE_FIRST")
        assert first.form != self.member(original, provider.name, "EXAMPLE_FIRST")
        assert missing.form.kind is SourceTypeKind.IMPORTED_MEMBER
        assert [gap.node_path for gap in self.observed(edited).limitations] == [(1,)]

        provider.write_text(self.source("providers/enum"), encoding="utf-8")
        restored = self.application.generate_map_cached("python", root, self.scan_policy(), cache)
        assert self.observed(restored).root.children[1].form == self.member(original, provider.name, "EXAMPLE_LAST")
        warm = ModwireApplication.create().generate_map_cached_with_diagnostics(
            "python", root, self.scan_policy(), cache
        )
        assert warm.outcome(CacheStage.CODE_MAP).hits == 1
        assert CodeMap.model_validate_json(warm.value.to_json()) == restored == original
