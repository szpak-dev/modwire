import hashlib
import shutil

import pytest

from .base_test import NativeExtractionTestCase


class TestSourceInventory(NativeExtractionTestCase):
    @pytest.mark.parametrize("names", (("small", "large") * 4, ("large",) + ("empty",) * 7))
    def test_mixed_source_sizes_preserve_every_file_and_repeated_result(self, names: tuple[str, ...]) -> None:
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
        for index, name in enumerate(names):
            shutil.copyfile(fixture / f"{name}.py", self.workspace / f"example_{index}.py")

        first = self.application.generate_map("python", str(self.workspace), self.scan_policy())
        repeated = self.application.generate_map("python", str(self.workspace), self.scan_policy())

        assert tuple(first.extraction.files) == tuple(f"example_{index}.py" for index in range(len(names)))
        for index, name in enumerate(names):
            source = first.extraction.files[f"example_{index}.py"]
            assert tuple(variable.name for variable in source.values) == expected_names[name]
        assert repeated == first

    def test_observation_preserves_line_counts_and_content_digests(self) -> None:
        fixture = self.repository / "tests/fixtures/source_line_counts"
        observation = self.application.observe_sources("python", str(fixture), self.scan_policy())

        assert {str(entry.source_id): entry.line_count for entry in observation.entries} == {
            "empty.py": 0,
            "cr.py": 2,
            "crlf.py": 2,
            "lf.py": 2,
            "unterminated.py": 1,
        }
        assert {str(source.source_id): source.content_digest for source in observation.manifest.sources} == {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in fixture.iterdir()
        }
