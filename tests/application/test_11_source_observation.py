import pytest
from pydantic import ValidationError

from modwire.application import SourceObservationInvalidatedError

from ..support.native_source import NativeSource
from .base_test import ApplicationTestCase


class TestSourceObservation(ApplicationTestCase):
    def test_changed_cache_hit_is_rejected_after_observation(self, native_source: NativeSource) -> None:
        root = self.project({native_source.path("src/example_cached"): native_source.before.read_text()})
        policy = self.scan_policy()
        options = self.cache_options("example-observation-cache-hit-drift")
        observation = self.application.observe_sources(native_source.language, root, policy)
        populated = self.application.generate_queryable_map_cached_from_observation_with_diagnostics(
            observation,
            options,
        )
        assert populated.value.source_ids() == (native_source.path("src/example_cached"),)
        (root / native_source.path("src/example_cached")).write_text(native_source.after.read_text(), encoding="utf-8")

        with pytest.raises(SourceObservationInvalidatedError) as raised:
            self.application.generate_queryable_map_cached_from_observation_with_diagnostics(observation, options)
        assert tuple(map(str, raised.value.added)) == ()
        assert tuple(map(str, raised.value.removed)) == ()
        assert tuple(map(str, raised.value.changed)) == (native_source.path("src/example_cached"),)

    def test_added_source_is_rejected_after_observation(self, native_source: NativeSource) -> None:
        root = self.project({native_source.path("src/example"): native_source.before.read_text()})
        policy = self.scan_policy()
        observation = self.application.observe_sources(native_source.language, root, policy)
        (root / native_source.path("src/example_added")).write_text(native_source.after.read_text(), encoding="utf-8")

        with pytest.raises(SourceObservationInvalidatedError) as raised:
            self.application.generate_queryable_map_cached_from_observation_with_diagnostics(
                observation,
                self.cache_options("example-observation-added"),
            )
        assert tuple(map(str, raised.value.added)) == (native_source.path("src/example_added"),)
        assert tuple(map(str, raised.value.removed)) == ()
        assert tuple(map(str, raised.value.changed)) == ()

    def test_removed_source_is_rejected_after_observation(self, native_source: NativeSource) -> None:
        root = self.project({native_source.path("src/example"): native_source.before.read_text()})
        observation = self.application.observe_sources(native_source.language, root, self.scan_policy())
        (root / native_source.path("src/example")).unlink()

        with pytest.raises(SourceObservationInvalidatedError) as raised:
            self.application.generate_queryable_map_cached_from_observation_with_diagnostics(
                observation,
                self.cache_options("example-observation-removed"),
            )
        assert tuple(map(str, raised.value.added)) == ()
        assert tuple(map(str, raised.value.removed)) == (native_source.path("src/example"),)
        assert tuple(map(str, raised.value.changed)) == ()

    def test_renamed_source_is_rejected_after_observation(self, native_source: NativeSource) -> None:
        root = self.project({native_source.path("src/example"): native_source.before.read_text()})
        observation = self.application.observe_sources(native_source.language, root, self.scan_policy())
        (root / native_source.path("src/example")).rename(root / native_source.path("src/example_renamed"))

        with pytest.raises(SourceObservationInvalidatedError) as raised:
            self.application.generate_queryable_map_cached_from_observation_with_diagnostics(
                observation,
                self.cache_options("example-observation-renamed"),
            )
        assert tuple(map(str, raised.value.added)) == (native_source.path("src/example_renamed"),)
        assert tuple(map(str, raised.value.removed)) == (native_source.path("src/example"),)
        assert tuple(map(str, raised.value.changed)) == ()

    def test_observation_is_immutable(self, native_source: NativeSource) -> None:
        root = self.project({native_source.path("src/example"): native_source.before.read_text()})
        observation = self.application.observe_sources(native_source.language, root, self.scan_policy())

        with pytest.raises(ValidationError, match="frozen_instance"):
            observation.files_found = 0

    def test_change_beneath_excluded_directory_preserves_the_supplied_observation(
        self, native_source: NativeSource
    ) -> None:
        root = self.project(
            {
                native_source.path("generated/example"): native_source.before.read_text(),
                native_source.path("src/example"): native_source.before.read_text(),
            }
        )
        policy = self.configured_scan_policy(("generated/**",), False)
        observation = self.application.observe_sources(native_source.language, root, policy)
        (root / native_source.path("generated/example")).write_text(native_source.after.read_text(), encoding="utf-8")

        result = self.application.generate_queryable_map_cached_from_observation_with_diagnostics(
            observation,
            self.cache_options("example-observation-excluded"),
        )

        assert result.value.source_ids() == (native_source.path("src/example"),)
        assert all(outcome.source_observation_reused for outcome in result.outcomes)

    def test_supplied_observation_matches_identity_map_and_diagnostics(self, native_source: NativeSource) -> None:
        root = self.project({native_source.path("src/example"): native_source.valid.read_text()})
        policy = self.scan_policy()
        options = self.cache_options(f"example-observation-{native_source.language}")
        observation = self.application.observe_sources(native_source.language, root, policy)

        supplied = self.application.generate_queryable_map_cached_from_observation_with_diagnostics(
            observation,
            options,
        )
        legacy = self.application.generate_queryable_map_cached_with_diagnostics(
            native_source.language, root, policy, options
        )

        assert observation.identity() == self.application.source_manifest_identity(native_source.language, root, policy)
        assert supplied.value.code_map.extraction.manifest == observation.manifest
        assert supplied.value == legacy.value
        assert all(outcome.source_observation_reused for outcome in supplied.outcomes)
        assert not any(outcome.source_observation_reused for outcome in legacy.outcomes)
