import pytest
from pydantic import ValidationError

from modwire.application import SourceObservationInvalidatedError

from .base_test import ApplicationTestCase


class TestSourceObservation(ApplicationTestCase):
    def test_changed_cache_hit_is_rejected_after_observation(self) -> None:
        root = self.project(
            self.fixture_files(
                "behavioral/application/11_source_observation/changed_cache_hit_is_rejected_after_observation"
            )
        )
        policy = self.scan_policy()
        options = self.cache_options("example-observation-cache-hit-drift")
        observation = self.application.observe_sources("python", root, policy)
        populated = self.application.generate_queryable_map_cached_from_observation_with_diagnostics(
            observation,
            options,
        )
        assert populated.value.source_ids() == ("src/example_cached.py",)
        (root / "src/example_cached.py").write_text(
            self.fixture_source("behavioral/application/11_source_observation/example_1.py"), encoding="utf-8"
        )

        with pytest.raises(SourceObservationInvalidatedError) as raised:
            self.application.generate_queryable_map_cached_from_observation_with_diagnostics(observation, options)
        assert tuple(map(str, raised.value.added)) == ()
        assert tuple(map(str, raised.value.removed)) == ()
        assert tuple(map(str, raised.value.changed)) == ("src/example_cached.py",)

    def test_added_source_is_rejected_after_observation(self) -> None:
        root = self.project(
            self.fixture_files(
                "behavioral/application/11_source_observation/added_source_is_rejected_after_observation"
            )
        )
        policy = self.scan_policy()
        observation = self.application.observe_sources("python", root, policy)
        (root / "src/example_added.py").write_text(
            self.fixture_source("behavioral/application/11_source_observation/example_2.py"), encoding="utf-8"
        )

        with pytest.raises(SourceObservationInvalidatedError) as raised:
            self.application.generate_queryable_map_cached_from_observation_with_diagnostics(
                observation,
                self.cache_options("example-observation-added"),
            )
        assert tuple(map(str, raised.value.added)) == ("src/example_added.py",)
        assert tuple(map(str, raised.value.removed)) == ()
        assert tuple(map(str, raised.value.changed)) == ()

    def test_removed_source_is_rejected_after_observation(self) -> None:
        root = self.project(
            self.fixture_files(
                "behavioral/application/11_source_observation/removed_source_is_rejected_after_observation"
            )
        )
        observation = self.application.observe_sources("python", root, self.scan_policy())
        (root / "src/example.py").unlink()

        with pytest.raises(SourceObservationInvalidatedError) as raised:
            self.application.generate_queryable_map_cached_from_observation_with_diagnostics(
                observation,
                self.cache_options("example-observation-removed"),
            )
        assert tuple(map(str, raised.value.added)) == ()
        assert tuple(map(str, raised.value.removed)) == ("src/example.py",)
        assert tuple(map(str, raised.value.changed)) == ()

    def test_renamed_source_is_rejected_after_observation(self) -> None:
        root = self.project(
            self.fixture_files(
                "behavioral/application/11_source_observation/renamed_source_is_rejected_after_observation"
            )
        )
        observation = self.application.observe_sources("python", root, self.scan_policy())
        (root / "src/example.py").rename(root / "src/example_renamed.py")

        with pytest.raises(SourceObservationInvalidatedError) as raised:
            self.application.generate_queryable_map_cached_from_observation_with_diagnostics(
                observation,
                self.cache_options("example-observation-renamed"),
            )
        assert tuple(map(str, raised.value.added)) == ("src/example_renamed.py",)
        assert tuple(map(str, raised.value.removed)) == ("src/example.py",)
        assert tuple(map(str, raised.value.changed)) == ()

    def test_observation_is_immutable(self) -> None:
        root = self.project(self.fixture_files("behavioral/application/11_source_observation/observation_is_immutable"))
        observation = self.application.observe_sources("python", root, self.scan_policy())

        with pytest.raises(ValidationError, match="frozen_instance"):
            observation.files_found = 0

    def test_change_beneath_excluded_directory_preserves_the_supplied_observation(self) -> None:
        root = self.project(
            self.fixture_files(
                "behavioral/application/11_source_observation/change_beneath_excluded_directory_preserves_the_supplied_observation"
            )
        )
        policy = self.configured_scan_policy(("generated/**",), False)
        observation = self.application.observe_sources("python", root, policy)
        (root / "generated/example.py").write_text(
            self.fixture_source("behavioral/application/11_source_observation/example_3.py"), encoding="utf-8"
        )

        result = self.application.generate_queryable_map_cached_from_observation_with_diagnostics(
            observation,
            self.cache_options("example-observation-excluded"),
        )

        assert result.value.source_ids() == ("src/example.py",)
        assert all(outcome.source_observation_reused for outcome in result.outcomes)

    @pytest.mark.parametrize(
        ("language", "source_path", "content"),
        (
            ("python", "src/example.py", "behavioral/application/11_source_observation/example_4.py"),
            ("typescript", "src/example.ts", "behavioral/application/11_source_observation/example_5.ts"),
            ("php", "src/example.php", "behavioral/application/11_source_observation/example_6.php"),
        ),
    )
    def test_supplied_observation_matches_identity_map_and_diagnostics(
        self,
        language: str,
        source_path: str,
        content: str,
    ) -> None:
        root = self.project({source_path: self.fixture_source(content)})
        policy = self.scan_policy()
        options = self.cache_options(f"example-observation-{language}")
        observation = self.application.observe_sources(language, root, policy)

        supplied = self.application.generate_queryable_map_cached_from_observation_with_diagnostics(
            observation,
            options,
        )
        legacy = self.application.generate_queryable_map_cached_with_diagnostics(language, root, policy, options)

        assert observation.identity() == self.application.source_manifest_identity(language, root, policy)
        assert supplied.value.code_map.extraction.manifest == observation.manifest
        assert supplied.value == legacy.value
        assert all(outcome.source_observation_reused for outcome in supplied.outcomes)
        assert not any(outcome.source_observation_reused for outcome in legacy.outcomes)
