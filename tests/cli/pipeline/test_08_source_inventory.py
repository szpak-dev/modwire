import hashlib
import shutil

import pytest

from ...support.native_source import NativeSource
from .base_test import NativeExtractionTestCase


class TestSourceInventory(NativeExtractionTestCase):
    @pytest.mark.parametrize("names", (("small", "large") * 4, ("large",) + ("empty",) * 7))
    def test_mixed_source_sizes_preserve_every_file_and_repeated_result(
        self, native_source: NativeSource, names: tuple[str, ...]
    ) -> None:
        fixture = self.repository / "tests/fixtures/batch_scheduling"
        expected_names = {
            "small": ("example_value",),
            "large": (
                "example_first",
                "example_second",
                "example_third",
                "example_fourth",
                "example_fifth",
                "example_sixth",
                "example_seventh",
                "example_eighth",
                "example_ninth",
            ),
            "empty": (),
        }
        paths = tuple(native_source.path(f"example_{index}") for index in range(len(names)))
        for path, name in zip(paths, names, strict=True):
            shutil.copyfile(fixture / native_source.path(name), self.workspace / path)

        first = self.application.generate_map(native_source.language, str(self.workspace), self.scan_policy())
        repeated = self.application.generate_map(native_source.language, str(self.workspace), self.scan_policy())

        assert tuple(first.extraction.files) == paths
        for index, name in enumerate(names):
            source = first.extraction.files[paths[index]]
            if native_source.language == "python":
                assert tuple(variable.name for variable in source.values) == expected_names[name]
            else:
                assert tuple(owner.name for owner in source.declarations) == tuple(
                    item.title().replace("_", "") for item in expected_names[name]
                )
        assert repeated == first

    def test_observation_preserves_line_counts_and_content_digests(self, native_source: NativeSource) -> None:
        fixture = self.repository / "tests/fixtures/source_line_counts"
        if native_source.language == "python":
            for source in fixture.glob("*.py"):
                shutil.copyfile(source, self.workspace / source.name)
        else:
            template = (fixture / native_source.path("example")).read_bytes().splitlines()
            assert len(template) == 2
            for name, separator in (("cr", b"\r"), ("crlf", b"\r\n"), ("lf", b"\n")):
                (self.workspace / native_source.path(name)).write_bytes(separator.join(template) + separator)
            (self.workspace / native_source.path("empty")).write_bytes(b"")
            (self.workspace / native_source.path("unterminated")).write_bytes(template[0])
        observation = self.application.observe_sources(native_source.language, str(self.workspace), self.scan_policy())

        assert {str(entry.source_id): entry.line_count for entry in observation.entries} == {
            f"empty{native_source.suffix}": 0,
            f"cr{native_source.suffix}": 2,
            f"crlf{native_source.suffix}": 2,
            f"lf{native_source.suffix}": 2,
            f"unterminated{native_source.suffix}": 1,
        }
        assert {str(source.source_id): source.content_digest for source in observation.manifest.sources} == {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in self.workspace.iterdir()
        }
