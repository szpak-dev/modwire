import shutil

import pytest

from ..base_test import CliTestCase


class TestSourceGrowthHappyPath(CliTestCase):
    @pytest.mark.parametrize(("language", "extension"), (("python", "py"), ("ruby", "rb")))
    def test_adding_a_source_preserves_existing_facts_and_canonical_output(self, language: str, extension: str) -> None:
        source_count = 64
        fixtures = self.repository / "tests/fixtures/implementation_manifest" / language
        small = fixtures / "no_calls/src" / f"example.{extension}"
        large = fixtures / "canonical/src" / f"example.{extension}"
        original_names = tuple(f"example_{index:04d}.{extension}" for index in range(source_count))
        for index, name in enumerate(original_names):
            shutil.copyfile(large if index % 3 == 0 else small, self.workspace / name)
        original = self.application.generate_map(language, self.workspace, self.scan_policy())

        added = f"example_{source_count:04d}.{extension}"
        expanded_names = (*original_names, added)
        shutil.copyfile(small, self.workspace / added)
        expanded = self.application.generate_map(language, self.workspace, self.scan_policy())
        repeated = self.application.generate_map(language, self.workspace, self.scan_policy())

        assert {name: expanded.extraction.files[name] for name in original_names} == original.extraction.files
        assert expanded.dependency_graph.edges == original.dependency_graph.edges
        assert tuple(expanded.extraction.files) == expanded_names
        assert tuple(source.relative_path for source in expanded.extraction.manifest.sources) == expanded_names
        assert repeated == expanded
        format = self.application.implementation_manifest_formats()[0]
        assert self.application.implementation_manifest(repeated, format) == self.application.implementation_manifest(
            expanded, format
        )
