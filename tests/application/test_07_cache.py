import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from modwire.application import CacheOptions, CacheStage, ModwireApplication

from ..support.native_source import NativeSource
from .base_test import ApplicationTestCase


class TestPersistentCache(ApplicationTestCase):
    def test_public_map_diagnostics_distinguish_cold_and_warm_cache_stages(self, native_source: NativeSource) -> None:
        root = self.workspace / "sources"
        shutil.copytree(self.repository / "tests/fixtures/cache_edits" / native_source.language / "before", root)
        options = self.cache_options("example-diagnostics")

        cold = self.application.generate_map_cached_with_diagnostics(
            native_source.language, root, self.scan_policy(), options
        )
        warm = self.application.generate_map_cached_with_diagnostics(
            native_source.language, root, self.scan_policy(), options
        )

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

    def test_warm_queryable_map_preserves_queries_and_serialized_facts(self, native_source: NativeSource) -> None:
        root = native_source.valid.parent
        options = self.cache_options("example-queryable-cache")
        cold = self.application.generate_queryable_map_cached_with_diagnostics(
            native_source.language, root, self.scan_policy(), options
        )
        warm = self.application.generate_queryable_map_cached_with_diagnostics(
            native_source.language, root, self.scan_policy(), options
        )

        assert warm.outcome(CacheStage.CODE_MAP).hits == 1
        assert warm.value.source_ids() == (native_source.valid.name,)
        assert warm.value.code_map.model_dump_json() == cold.value.code_map.model_dump_json()
        assert warm.value.classes().first().item.name == "ExampleValue"

    def test_public_map_diagnostics_report_partial_source_reuse(self, native_source: NativeSource) -> None:
        root = self.project(
            {
                native_source.path("src/example_first"): native_source.valid.read_text(),
                native_source.path("src/example_second"): native_source.before.read_text(),
            }
        )
        options = self.cache_options("example-partial-diagnostics")
        self.application.generate_map_cached_with_diagnostics(native_source.language, root, self.scan_policy(), options)
        (root / native_source.path("src/example_second")).write_text(native_source.after.read_text(), encoding="utf-8")

        changed = self.application.generate_map_cached_with_diagnostics(
            native_source.language, root, self.scan_policy(), options
        )

        extraction = changed.outcome(CacheStage.EXTRACTION)
        code_map = changed.outcome(CacheStage.CODE_MAP)
        assert (extraction.hits, extraction.misses, extraction.computed, extraction.stored) == (1, 1, 1, 1)
        assert extraction.invalidated == 0
        assert (code_map.hits, code_map.misses, code_map.computed, code_map.stored) == (0, 1, 1, 1)

    def test_public_map_diagnostics_report_invalidated_entries(self, native_source: NativeSource) -> None:
        root = self.repository / "tests/fixtures/cache_edits" / native_source.language / "before"
        options = self.cache_options("example-invalidated-diagnostics")
        expected = self.application.generate_map_cached_with_diagnostics(
            native_source.language, root, self.scan_policy(), options
        )
        for path in (self.workspace / "cache").rglob("*.cache"):
            path.write_bytes(b"not-a-cache-entry")

        recovered = self.application.generate_map_cached_with_diagnostics(
            native_source.language, root, self.scan_policy(), options
        )

        assert recovered.value == expected.value
        assert recovered.outcome(CacheStage.EXTRACTION).invalidated == 1
        assert recovered.outcome(CacheStage.EXTRACTION).misses == 1
        assert recovered.outcome(CacheStage.CODE_MAP).invalidated == 1
        assert recovered.outcome(CacheStage.CODE_MAP).misses == 1

    def test_public_report_diagnostics_distinguish_cold_and_warm_results(self, native_source: NativeSource) -> None:
        root = self.project({native_source.path("src/example"): native_source.before.read_text()})
        options = self.cache_options("example-report-diagnostics")
        code_map = self.application.generate_queryable_map_cached(
            native_source.language, root, self.scan_policy(), options
        )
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

    def test_warm_code_map_matches_the_uncached_public_result(self, native_source: NativeSource) -> None:
        root = self.workspace / "sources"
        shutil.copytree(self.repository / "tests/fixtures/cache_edits" / native_source.language / "before", root)
        options = self.cache_options("example-warm")

        expected = self.application.generate_map(native_source.language, root, self.scan_policy())
        cold = self.application.generate_map_cached(native_source.language, root, self.scan_policy(), options)
        warm = self.application.generate_map_cached(native_source.language, root, self.scan_policy(), options)

        assert cold == expected
        assert warm == expected
        assert tuple((self.workspace / "cache").rglob("*.cache"))

    def test_empty_cached_project_observes_a_new_source(self, native_source: NativeSource) -> None:
        root = self.project({})
        options = self.cache_options("example-empty-project")
        empty = self.application.generate_map_cached_with_diagnostics(
            native_source.language, root, self.scan_policy(), options
        )
        shutil.copyfile(native_source.valid, root / native_source.valid.name)

        changed = self.application.generate_map_cached_with_diagnostics(
            native_source.language, root, self.scan_policy(), options
        )
        warm = self.application.generate_map_cached_with_diagnostics(
            native_source.language, root, self.scan_policy(), options
        )

        assert not empty.value.extraction.files
        assert tuple(changed.value.extraction.files) == (native_source.valid.name,)
        assert changed.outcome(CacheStage.CODE_MAP).hits == 0
        assert changed.outcome(CacheStage.CODE_MAP).misses == 1
        assert warm.value == changed.value
        assert warm.outcome(CacheStage.CODE_MAP).hits == 1

    def test_same_size_edit_invalidates_cached_source_content(self, native_source: NativeSource) -> None:
        root = self.workspace / "sources"
        shutil.copytree(self.repository / "tests/fixtures/cache_edits" / native_source.language / "before", root)
        options = self.cache_options("example-edit")
        before = self.application.generate_queryable_map_cached(
            native_source.language, root, self.scan_policy(), options
        )

        shutil.copytree(
            self.repository / "tests/fixtures/cache_edits" / native_source.language / "after", root, dirs_exist_ok=True
        )
        after = self.application.generate_queryable_map_cached(
            native_source.language, root, self.scan_policy(), options
        )

        assert native_source.before.stat().st_size == native_source.after.stat().st_size
        before_source = next(iter(before.code_map.extraction.files.values()))
        after_source = next(iter(after.code_map.extraction.files.values()))
        if native_source.language == "java":
            assert not before_source.functions and not after_source.functions
            assert before_source.declarations[0].methods[0].name == "example_one"
            assert after_source.declarations[0].methods[0].name == "example_two"
        else:
            assert before.functions().first().item.name == "example_one"
            assert after.functions().first().item.name == "example_two"
        assert {identity for identity, _ in before_source.declaration_placements()}.isdisjoint(
            identity for identity, _ in after_source.declaration_placements()
        )

    def test_source_set_changes_track_additions_deletions_and_renames(self, native_source: NativeSource) -> None:
        root = self.project({native_source.path("src/example_first"): native_source.valid.read_text()})
        options = self.cache_options("example-source-set")
        first = self.application.generate_queryable_map_cached(
            native_source.language, root, self.scan_policy(), options
        )

        (root / native_source.path("src/example_first")).rename(root / native_source.path("src/example_renamed"))
        (root / native_source.path("src/example_second")).write_text(native_source.after.read_text(), encoding="utf-8")
        changed = self.application.generate_queryable_map_cached(
            native_source.language, root, self.scan_policy(), options
        )
        (root / native_source.path("src/example_renamed")).unlink()
        final = self.application.generate_queryable_map_cached(
            native_source.language, root, self.scan_policy(), options
        )

        assert first.source_ids() == (native_source.path("src/example_first"),)
        assert changed.source_ids() == (
            native_source.path("src/example_renamed"),
            native_source.path("src/example_second"),
        )
        assert final.source_ids() == (native_source.path("src/example_second"),)

    def test_source_set_change_rebuilds_import_resolution_for_unchanged_sources(
        self, native_source: NativeSource
    ) -> None:
        fixtures = self.repository / "tests/fixtures/code_map/reference_shop/languages" / native_source.language
        root = self.workspace / "project"
        payments = Path("src/commerce/payments")
        shutil.copytree(fixtures / payments, root / payments)
        options = self.cache_options("example-resolution")
        before = self.application.generate_queryable_map_cached(
            native_source.language, root, self.scan_policy(), options
        )

        (provider,) = (root / payments / "domain/model").glob(f"*{native_source.suffix}")
        provider.unlink()
        after = self.application.generate_queryable_map_cached(
            native_source.language, root, self.scan_policy(), options
        )

        assert before.dependency_edges().first().edge.resolution == "resolved"
        assert after.dependency_edges().first().edge.resolution != "resolved"
        assert after.dependency_edges().first().edge.to_id is None

    def test_corrupt_entries_recover_as_cache_misses(self, native_source: NativeSource) -> None:
        root = self.project({native_source.path("src/example"): native_source.before.read_text()})
        options = self.cache_options("example-corruption")
        expected = self.application.generate_map_cached(native_source.language, root, self.scan_policy(), options)
        for path in (self.workspace / "cache").rglob("*.cache"):
            path.write_bytes(b"not-a-cache-entry")

        recovered = self.application.generate_map_cached(native_source.language, root, self.scan_policy(), options)

        assert recovered == expected

    def test_reports_are_identical_across_cold_warm_and_uncached_paths(self, native_source: NativeSource) -> None:
        root = self.project({native_source.path("src/example"): native_source.before.read_text()})
        options = self.cache_options("example-reports")
        code_map = self.application.generate_queryable_map_cached(
            native_source.language, root, self.scan_policy(), options
        )
        config = self.example_configuration()

        expected = self.application.analyze(code_map, config)
        cold = self.application.analyze_cached(code_map, config, options)
        warm = self.application.analyze_cached(code_map, config, options)

        assert cold == expected
        assert warm == expected

    def test_effective_configuration_change_invalidates_cached_reports(self, native_source: NativeSource) -> None:
        root = self.project({native_source.path("src/example"): native_source.before.read_text()})
        options = self.cache_options("example-configuration")
        code_map = self.application.generate_queryable_map_cached(
            native_source.language, root, self.scan_policy(), options
        )
        limit = "max_classes_per_file" if native_source.language == "java" else "max_functions_per_file"
        strict = self.application.configure(
            {"shape": {"realms": [{"name": "example-source", "match": "src", "shape": {limit: 0}}]}}
        )
        permissive = self.application.configure(
            {"shape": {"realms": [{"name": "example-source", "match": "src", "shape": {limit: 1}}]}}
        )

        strict_reports = self.application.analyze_cached(code_map, strict, options)
        permissive_reports = self.application.analyze_cached(code_map, permissive, options)

        assert strict_reports == self.application.analyze(code_map, strict)
        assert permissive_reports == self.application.analyze(code_map, permissive)
        assert strict_reports != permissive_reports

    def test_concurrent_requests_never_expose_partial_entries(self, native_source: NativeSource) -> None:
        root = self.project({native_source.path("src/example"): native_source.before.read_text()})
        options = self.cache_options("example-concurrent")

        with ThreadPoolExecutor(max_workers=4) as executor:
            results = tuple(
                executor.map(
                    lambda _: self.application.generate_map_cached(
                        native_source.language, root, self.scan_policy(), options
                    ),
                    range(4),
                )
            )

        assert all(result == results[0] for result in results[1:])

    def test_clear_removes_only_the_selected_cache_namespace(self, native_source: NativeSource) -> None:
        root = self.project({native_source.path("src/example"): native_source.before.read_text()})
        selected = self.cache_options("example-selected")
        retained = self.cache_options("example-retained")
        expected = self.application.generate_map_cached(native_source.language, root, self.scan_policy(), selected)
        self.application.generate_map_cached(native_source.language, root, self.scan_policy(), retained)
        before = set((self.workspace / "cache").rglob("*.cache"))

        self.application.clear_cache(selected)

        after = set((self.workspace / "cache").rglob("*.cache"))
        assert root.joinpath(native_source.path("src/example")).is_file()
        assert after
        assert after < before
        for options, hits in ((retained, 1), (selected, 0), (selected, 1)):
            reopened = ModwireApplication.create().generate_map_cached_with_diagnostics(
                native_source.language, root, self.scan_policy(), options
            )
            assert reopened.value == expected
            outcome = reopened.outcome(CacheStage.CODE_MAP)
            assert (outcome.namespace, outcome.hits, outcome.misses) == (options.namespace, hits, 1 - hits)

    def test_storage_limit_is_enforced_after_each_public_operation(self, native_source: NativeSource) -> None:
        root = self.project({native_source.path("src/example"): native_source.before.read_text()})
        options = CacheOptions(directory=str(self.workspace / "cache"), namespace="example-limit", max_bytes=1)

        result = self.application.generate_map_cached(native_source.language, root, self.scan_policy(), options)

        assert result.extraction.files
        assert sum(path.stat().st_size for path in (self.workspace / "cache").rglob("*.cache")) <= 1
