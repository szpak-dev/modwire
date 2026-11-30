import hashlib
import json
import os
import shutil
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from copy import copy
from pathlib import Path
from typing import Any

import pytest

from modwire.application import CacheOptions, CacheStage, CodeMap

from .base_test import ApplicationTestCase


class TestPersistentCache(ApplicationTestCase):
    def tamper_cache_payload(self, path: Path, mutate: Callable[[dict[str, Any]], None]) -> None:
        envelope: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        mutate(envelope["payload"])
        payload = json.dumps(
            envelope["payload"],
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
        envelope["payload_digest"] = hashlib.sha256(payload).hexdigest()
        path.write_text(
            json.dumps(envelope, ensure_ascii=False, separators=(",", ":"), sort_keys=True),
            encoding="utf-8",
        )

    def remove_member_evidence(self, payload: dict[str, Any]) -> None:
        member = next(
            coverage for coverage in payload["producer"]["relationship_capabilities"] if coverage["family"] == "member"
        )
        member["evidence_requirements"] = []

    @pytest.mark.parametrize("language", ("python", "ruby"))
    def test_public_map_diagnostics_distinguish_cold_and_warm_cache_stages(self, language: str) -> None:
        root = self.workspace / "sources"
        shutil.copytree(self.repository / "tests/fixtures/cache_edits" / language / "before", root)
        options = self.cache_options("example-diagnostics")

        cold = self.application.generate_map_cached_with_diagnostics(language, root, self.scan_policy(), options)
        warm = self.application.generate_map_cached_with_diagnostics(language, root, self.scan_policy(), options)

        assert cold.value == warm.value
        assert cold.outcome(CacheStage.EXTRACTION).to_dict() == {
            "stage": "extraction",
            "namespace": "example-diagnostics",
            "hits": 0,
            "misses": 1,
            "invalidated": 0,
            "computed": 1,
            "stored": 1,
            "source_observation_reused": False,
        }
        assert cold.outcome(CacheStage.CODE_MAP).to_dict() == {
            "stage": "code-map",
            "namespace": "example-diagnostics",
            "hits": 0,
            "misses": 1,
            "invalidated": 0,
            "computed": 1,
            "stored": 1,
            "source_observation_reused": False,
        }
        assert warm.outcome(CacheStage.EXTRACTION).hits == 1
        assert warm.outcome(CacheStage.EXTRACTION).misses == 0
        assert warm.outcome(CacheStage.CODE_MAP).hits == 1
        assert warm.outcome(CacheStage.CODE_MAP).misses == 0

    def test_warm_queryable_map_validates_the_external_map_once(self) -> None:
        root = self.project({"src/example.py": "def example():\n    return 1\n"})
        options = self.cache_options("example-single-map-validation")
        cold = self.application.generate_queryable_map_cached_with_diagnostics(
            "python", root, self.scan_policy(), options
        )
        calls: list[CodeMap] = []
        validate = CodeMap.validate_facts

        def counted(code_map: CodeMap) -> CodeMap:
            calls.append(code_map)
            return validate(code_map)

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(CodeMap, "validate_facts", counted)
            warm = self.application.generate_queryable_map_cached_with_diagnostics(
                "python", root, self.scan_policy(), options
            )

        assert warm.outcome(CacheStage.CODE_MAP).hits == 1
        assert warm.value.cm == cold.value.cm
        assert len(calls) == 1

    def test_public_map_diagnostics_report_partial_source_reuse(self) -> None:
        root = self.project(
            {
                "src/example_first.py": "def example_first():\n    return 1\n",
                "src/example_second.py": "def example_second():\n    return 2\n",
            }
        )
        options = self.cache_options("example-partial-diagnostics")
        self.application.generate_map_cached_with_diagnostics("python", root, self.scan_policy(), options)
        (root / "src/example_second.py").write_text("def example_changed():\n    return 2\n", encoding="utf-8")

        changed = self.application.generate_map_cached_with_diagnostics("python", root, self.scan_policy(), options)

        extraction = changed.outcome(CacheStage.EXTRACTION)
        code_map = changed.outcome(CacheStage.CODE_MAP)
        assert (extraction.hits, extraction.misses, extraction.computed, extraction.stored) == (1, 1, 1, 1)
        assert extraction.invalidated == 0
        assert (code_map.hits, code_map.misses, code_map.computed, code_map.stored) == (0, 1, 1, 1)

    @pytest.mark.parametrize("language", ("python", "ruby"))
    def test_public_map_diagnostics_report_invalidated_entries(self, language: str) -> None:
        root = self.repository / "tests/fixtures/cache_edits" / language / "before"
        options = self.cache_options("example-invalidated-diagnostics")
        expected = self.application.generate_map_cached_with_diagnostics(language, root, self.scan_policy(), options)
        for path in (self.workspace / "cache").rglob("*.cache"):
            path.write_bytes(b"not-a-cache-entry")

        recovered = self.application.generate_map_cached_with_diagnostics(language, root, self.scan_policy(), options)

        assert recovered.value == expected.value
        assert recovered.outcome(CacheStage.EXTRACTION).invalidated == 1
        assert recovered.outcome(CacheStage.EXTRACTION).misses == 1
        assert recovered.outcome(CacheStage.CODE_MAP).invalidated == 1
        assert recovered.outcome(CacheStage.CODE_MAP).misses == 1

    def test_semantically_invalid_source_cache_recovers_without_changing_source(self) -> None:
        root = self.project({"src/example.py": "def example_value():\n    return 1\n"})
        source = root / "src/example.py"
        options = self.cache_options("example-semantic-source-corruption")
        expected = self.application.generate_map_cached_with_diagnostics("python", root, self.scan_policy(), options)
        source_cache = next((self.workspace / "cache").rglob("source/*.cache"))
        code_map_cache = next((self.workspace / "cache").rglob("code-map/*.cache"))
        original_source = source.read_bytes()
        self.tamper_cache_payload(
            source_cache,
            lambda payload: payload["functions"].append(payload["functions"][0]),
        )
        code_map_cache.unlink()

        recovered = self.application.generate_map_cached_with_diagnostics("python", root, self.scan_policy(), options)
        reused = self.application.generate_map_cached_with_diagnostics("python", root, self.scan_policy(), options)

        assert source.read_bytes() == original_source
        assert recovered.value == expected.value
        assert recovered.outcome(CacheStage.EXTRACTION).invalidated == 1
        assert recovered.outcome(CacheStage.EXTRACTION).misses == 1
        assert recovered.outcome(CacheStage.CODE_MAP).misses == 1
        assert reused.outcome(CacheStage.EXTRACTION).hits == 1
        assert reused.outcome(CacheStage.CODE_MAP).hits == 1

    def test_semantically_invalid_code_map_cache_recovers_without_changing_source(self) -> None:
        root = self.project({"src/example.py": "def example_value():\n    return 1\n"})
        source = root / "src/example.py"
        options = self.cache_options("example-semantic-map-corruption")
        expected = self.application.generate_map_cached_with_diagnostics("python", root, self.scan_policy(), options)
        code_map_cache = next((self.workspace / "cache").rglob("code-map/*.cache"))
        original_source = source.read_bytes()

        self.tamper_cache_payload(code_map_cache, self.remove_member_evidence)

        recovered = self.application.generate_map_cached_with_diagnostics("python", root, self.scan_policy(), options)
        reused = self.application.generate_map_cached_with_diagnostics("python", root, self.scan_policy(), options)

        assert source.read_bytes() == original_source
        assert recovered.value == expected.value
        assert recovered.outcome(CacheStage.EXTRACTION).hits == 1
        assert recovered.outcome(CacheStage.CODE_MAP).invalidated == 1
        assert recovered.outcome(CacheStage.CODE_MAP).misses == 1
        assert reused.outcome(CacheStage.EXTRACTION).hits == 1
        assert reused.outcome(CacheStage.CODE_MAP).hits == 1

    def test_public_report_diagnostics_distinguish_cold_and_warm_results(self) -> None:
        root = self.project({"src/example.py": "def example_function():\n    return 1\n"})
        options = self.cache_options("example-report-diagnostics")
        code_map = self.application.generate_queryable_map_cached("python", root, self.scan_policy(), options)
        config = self.example_configuration()

        cold = self.application.analyze_cached_with_diagnostics(code_map, config, options)
        warm = self.application.analyze_cached_with_diagnostics(code_map, config, options)

        assert cold.value == warm.value
        assert cold.outcome(CacheStage.REPORTS).to_dict() == {
            "stage": "reports",
            "namespace": "example-report-diagnostics",
            "hits": 0,
            "misses": 1,
            "invalidated": 0,
            "computed": 1,
            "stored": 1,
            "source_observation_reused": False,
        }
        assert warm.outcome(CacheStage.REPORTS).hits == 1
        assert warm.outcome(CacheStage.REPORTS).misses == 0

    @pytest.mark.parametrize("language", ("python", "ruby"))
    def test_warm_code_map_matches_the_uncached_public_result(self, language: str) -> None:
        root = self.workspace / "sources"
        shutil.copytree(self.repository / "tests/fixtures/cache_edits" / language / "before", root)
        options = self.cache_options("example-warm")

        expected = self.application.generate_map(language, root, self.scan_policy())
        cold = self.application.generate_map_cached(language, root, self.scan_policy(), options)
        warm = self.application.generate_map_cached(language, root, self.scan_policy(), options)

        assert cold == expected
        assert warm == expected
        assert tuple((self.workspace / "cache").rglob("*.cache"))

    def test_empty_source_map_is_not_reused_after_batch_semantics_change(self) -> None:
        root = self.project({})
        options = self.cache_options("example-empty-runtime-change")
        policy = self.scan_policy()
        self.application.generate_map_cached("python", root, policy, options)
        request = self.application.extraction.request("python", str(root))
        changed_strategy = copy(request.strategy)
        changed_strategy.batch_config = request.batch_config.model_copy(update={"size": request.batch_config.size + 1})
        changed_request = request.model_copy(update={"strategy": changed_strategy})

        changed_observation = self.application.cli.observe(changed_request, policy)
        changed_plan = self.application.cli.prepare_cache(changed_observation)
        changed = self.application.cli.cached_code_map(changed_plan, options)

        assert changed.value is None
        assert changed.outcome(CacheStage.CODE_MAP).hits == 0
        assert changed.outcome(CacheStage.CODE_MAP).misses == 1

    def test_exact_map_hit_does_not_load_sources_or_maintain_the_source_set(self) -> None:
        root = self.project({"src/example.py": "def example_function():\n    return 1\n"})
        options = self.cache_options("example-map-first")
        expected = self.application.generate_map_cached("python", root, self.scan_policy(), options)
        untouched = tuple(
            path for path in (self.workspace / "cache").rglob("*.cache") if path.parent.name in {"source", "source-set"}
        )
        old_access_ns = 1_000_000_000
        for path in untouched:
            os.utime(path, ns=(old_access_ns, path.stat().st_mtime_ns))

        actual = self.application.generate_map_cached("python", root, self.scan_policy(), options)

        assert actual == expected
        assert {path.parent.name for path in untouched} == {"source", "source-set"}
        assert all(path.stat().st_atime_ns == old_access_ns for path in untouched)

    def test_unchanged_source_set_is_not_rewritten_after_a_code_map_miss(self) -> None:
        root = self.project({"src/example.py": "def example_function():\n    return 1\n"})
        options = self.cache_options("example-source-set-no-op")
        expected = self.application.generate_map_cached("python", root, self.scan_policy(), options)
        source_set = next((self.workspace / "cache").rglob("source-set/*.cache"))
        code_map = next((self.workspace / "cache").rglob("code-map/*.cache"))
        source_set_modified_ns = source_set.stat().st_mtime_ns
        code_map.unlink()

        actual = self.application.generate_map_cached("python", root, self.scan_policy(), options)

        assert actual == expected
        assert source_set.stat().st_mtime_ns == source_set_modified_ns

    def test_invalid_capacity_ledger_is_recovered_by_a_public_cache_operation(self) -> None:
        root = self.project({"src/example.py": "class ExampleValue:\n    pass\n"})
        options = self.cache_options("example-ledger-recovery")
        expected = self.application.generate_map_cached("python", root, self.scan_policy(), options)
        state = next((self.workspace / "cache").rglob(".modwire-cache-state.json"))
        state.write_text("not-a-ledger", encoding="utf-8")

        actual = self.application.generate_map_cached("python", root, self.scan_policy(), options)

        recovered = json.loads(state.read_text(encoding="utf-8"))
        entries = tuple((self.workspace / "cache").rglob("*.cache"))
        assert actual == expected
        assert recovered["total_bytes"] == sum(path.stat().st_size for path in entries)
        assert recovered["entry_count"] == len(entries)

    @pytest.mark.parametrize("language", ("python", "ruby"))
    def test_same_size_edit_invalidates_cached_source_content(self, language: str) -> None:
        root = self.workspace / "sources"
        shutil.copytree(self.repository / "tests/fixtures/cache_edits" / language / "before", root)
        options = self.cache_options("example-edit")
        before = self.application.generate_queryable_map_cached(language, root, self.scan_policy(), options)

        shutil.copytree(self.repository / "tests/fixtures/cache_edits" / language / "after", root, dirs_exist_ok=True)
        after = self.application.generate_queryable_map_cached(language, root, self.scan_policy(), options)

        assert before.functions().first().item.name == "example_one"
        assert after.functions().first().item.name == "example_two"
        before_source = next(iter(before.code_map.extraction.files.values()))
        after_source = next(iter(after.code_map.extraction.files.values()))
        assert {identity for identity, _ in before_source.declaration_placements()}.isdisjoint(
            identity for identity, _ in after_source.declaration_placements()
        )

    def test_source_set_changes_track_additions_deletions_and_renames(self) -> None:
        root = self.project({"src/example_first.py": "class ExampleFirst:\n    pass\n"})
        options = self.cache_options("example-source-set")
        first = self.application.generate_queryable_map_cached("python", root, self.scan_policy(), options)

        (root / "src/example_first.py").rename(root / "src/example_renamed.py")
        (root / "src/example_second.py").write_text("class ExampleSecond:\n    pass\n", encoding="utf-8")
        changed = self.application.generate_queryable_map_cached("python", root, self.scan_policy(), options)
        (root / "src/example_renamed.py").unlink()
        final = self.application.generate_queryable_map_cached("python", root, self.scan_policy(), options)

        assert first.source_ids() == ("src/example_first.py",)
        assert changed.source_ids() == ("src/example_renamed.py", "src/example_second.py")
        assert final.source_ids() == ("src/example_second.py",)

    def test_source_set_change_rebuilds_import_resolution_for_unchanged_sources(self) -> None:
        root = self.project(
            {
                "example_package/example_value.py": "class ExampleValue:\n    pass\n",
                "example_package/example_consumer.py": ("from example_package.example_value import ExampleValue\n"),
            }
        )
        options = self.cache_options("example-resolution")
        before = self.application.generate_queryable_map_cached("python", root, self.scan_policy(), options)

        (root / "example_package/example_value.py").unlink()
        after = self.application.generate_queryable_map_cached("python", root, self.scan_policy(), options)

        assert before.dependency_edges().first().edge.resolution == "resolved"
        assert after.dependency_edges().first().edge.resolution != "resolved"
        assert after.dependency_edges().first().edge.to_id is None

    def test_corrupt_entries_recover_as_cache_misses(self) -> None:
        root = self.project({"src/example.py": "class ExampleValue:\n    pass\n"})
        options = self.cache_options("example-corruption")
        expected = self.application.generate_map_cached("python", root, self.scan_policy(), options)
        for path in (self.workspace / "cache").rglob("*.cache"):
            path.write_bytes(b"not-a-cache-entry")

        recovered = self.application.generate_map_cached("python", root, self.scan_policy(), options)

        assert recovered == expected

    def test_reports_are_identical_across_cold_warm_and_uncached_paths(self) -> None:
        root = self.project({"src/example.py": "def example_function():\n    return 1\n"})
        options = self.cache_options("example-reports")
        code_map = self.application.generate_queryable_map_cached("python", root, self.scan_policy(), options)
        config = self.example_configuration()

        expected = self.application.analyze(code_map, config)
        cold = self.application.analyze_cached(code_map, config, options)
        warm = self.application.analyze_cached(code_map, config, options)

        assert cold == expected
        assert warm == expected

    def test_effective_configuration_change_invalidates_cached_reports(self) -> None:
        root = self.project({"src/example.py": "def example_function():\n    return 1\n"})
        options = self.cache_options("example-configuration")
        code_map = self.application.generate_queryable_map_cached("python", root, self.scan_policy(), options)
        strict = self.application.configure({"shape": {"realms": [{"name": "example-source", "match": "src"}]}})
        permissive = self.application.configure(
            {"shape": {"realms": [{"name": "example-source", "match": "src", "shape": {"max_functions_per_file": 1}}]}}
        )

        strict_reports = self.application.analyze_cached(code_map, strict, options)
        permissive_reports = self.application.analyze_cached(code_map, permissive, options)

        assert strict_reports == self.application.analyze(code_map, strict)
        assert permissive_reports == self.application.analyze(code_map, permissive)
        assert strict_reports != permissive_reports

    def test_concurrent_requests_never_expose_partial_entries(self) -> None:
        root = self.project({"src/example.py": "class ExampleValue:\n    pass\n"})
        options = self.cache_options("example-concurrent")

        with ThreadPoolExecutor(max_workers=4) as executor:
            results = tuple(
                executor.map(
                    lambda _: self.application.generate_map_cached("python", root, self.scan_policy(), options),
                    range(4),
                )
            )

        assert all(result == results[0] for result in results[1:])

    def test_clear_removes_only_the_selected_cache_namespace(self) -> None:
        root = self.project({"src/example.py": "class ExampleValue:\n    pass\n"})
        selected = self.cache_options("example-selected")
        retained = self.cache_options("example-retained")
        self.application.generate_map_cached("python", root, self.scan_policy(), selected)
        self.application.generate_map_cached("python", root, self.scan_policy(), retained)
        before = set((self.workspace / "cache").rglob("*.cache"))

        self.application.clear_cache(selected)

        after = set((self.workspace / "cache").rglob("*.cache"))
        assert root.joinpath("src/example.py").is_file()
        assert after
        assert after < before

    def test_storage_limit_is_enforced_after_each_public_operation(self) -> None:
        root = self.project({"src/example.py": "class ExampleValue:\n    pass\n"})
        options = CacheOptions(directory=str(self.workspace / "cache"), namespace="example-limit", max_bytes=1)

        result = self.application.generate_map_cached("python", root, self.scan_policy(), options)

        assert result.extraction.files
        assert sum(path.stat().st_size for path in (self.workspace / "cache").rglob("*.cache")) <= 1
