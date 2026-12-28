import shutil

import pytest

from modwire.application import (
    CacheStage,
    CodeMap,
    InventoryStatus,
    ModwireApplication,
)

from ...support.code_map_fixture.language_capability_matrix.values.names.language_id import LanguageId
from .base import ComputedPropertyCase


class TestRecovery(ComputedPropertyCase):
    def test_cached_source_changes_deletion_and_recovery_preserve_completeness(self) -> None:
        self.copy_python_scenario("supported/direct.py")
        cache = self.cache_options("example-computed-recovery")
        first = self.application.generate_map_cached("python", str(self.workspace), self.scan_policy(), cache)
        self.copy_python_scenario("recovery.py")
        changed = ModwireApplication.create().generate_map_cached(
            "python", str(self.workspace), self.scan_policy(), cache
        )
        assert self.owner(changed, "ExampleProperties").inventory.properties.status is InventoryStatus.INCOMPLETE
        assert not self.owner(changed, "ExampleProperties").properties
        (self.workspace / "example.py").unlink()
        deleted = self.application.generate_map_cached("python", str(self.workspace), self.scan_policy(), cache)
        assert not deleted.extraction.files
        self.copy_python_scenario("supported/direct.py")
        recovered = ModwireApplication.create().generate_map_cached(
            "python", str(self.workspace), self.scan_policy(), cache
        )
        assert recovered == first
        assert self.owner(recovered, "ExampleProperties").inventory.properties.status is InventoryStatus.COMPLETE

    @pytest.mark.parametrize("language", ("python", "typescript", "java", "php", "ruby"))
    def test_authored_matrix_detects_property_changes_and_recovers(self, language: str) -> None:
        binding = self.binding(language)
        root = self.workspace / "example"
        shutil.copytree(self.contract.binding_root(binding), root)
        source = root / binding.fixture.sources[0].value
        mutation = self.repository / "tests/fixtures/computed_properties/mutations" / language / source.name
        shutil.copyfile(mutation, source)
        changed = self.application.generate_map(language, str(root), self.contract.binding_policy(binding))
        results = self.contract.evaluate_binding(self.application, LanguageId(language), changed, binding)
        assert any(not item.satisfied and "type evidence" in item.subject for item in results)
        shutil.copyfile(self.contract.binding_root(binding) / binding.fixture.sources[0].value, source)
        recovered = self.application.generate_map(language, str(root), self.contract.binding_policy(binding))
        results = self.contract.evaluate_binding(self.application, LanguageId(language), recovered, binding)
        assert results and all(item.satisfied for item in results)

    @pytest.mark.parametrize("language", ("python", "typescript", "java", "php", "ruby"))
    def test_public_round_trip_and_reopened_cache_preserve_computed_property_evidence(self, language: str) -> None:
        root = self.repository / "tests/fixtures/code_map/computed_properties" / language
        cache = self.cache_options(f"example-computed-{language}")
        expected = self.example_map(language)
        cold = self.application.generate_map_cached_with_diagnostics(language, str(root), self.scan_policy(), cache)
        warm = ModwireApplication.create().generate_map_cached_with_diagnostics(
            language, str(root), self.scan_policy(), cache
        )
        assert cold.value == warm.value == expected
        assert cold.outcome(CacheStage.CODE_MAP).stored == 1
        assert warm.outcome(CacheStage.CODE_MAP).hits == 1
        assert warm.outcome(CacheStage.CODE_MAP).computed == 0
        assert CodeMap.model_validate_json(expected.to_json()) == expected
