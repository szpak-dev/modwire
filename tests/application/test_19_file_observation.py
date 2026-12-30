import hashlib
import json
import os
import shutil
from pathlib import Path

import pytest
from pydantic import ValidationError

from modwire.application import (
    FileObservation,
    InvalidSourceRootError,
    InventoryStatus,
    ModwireErrorCode,
    PipelineValidationError,
    PipelineViolation,
    SourceAccessError,
)

from ..support.native_source import NativeSource
from .base_test import ApplicationTestCase


class TestFileObservation(ApplicationTestCase):
    def example_files(self, scenario: str) -> Path:
        root = self.project({})
        shutil.copytree(self.repository / "tests/fixtures/file_observation" / scenario, root, dirs_exist_ok=True)
        return root

    @pytest.mark.parametrize(
        "path",
        (
            "/example.txt",
            "../example.txt",
            "example/../example.txt",
            "./example.txt",
            "example//file.txt",
            "example\0.txt",
        ),
    )
    def test_deserialization_rejects_non_normalized_entry_paths(self, path: str) -> None:
        root = self.example_files("mixed")
        observation = self.application.observe_files(str(root), self.scan_policy())
        payload = observation.model_dump(mode="json")
        payload["entries"][0]["relative_path"] = path

        with pytest.raises(PipelineValidationError) as raised:
            FileObservation.model_validate_json(json.dumps(payload))

        assert raised.value.violation is PipelineViolation.NON_NORMALIZED_FILE_PATH
        assert raised.value.subject == path

    @pytest.mark.parametrize("indices", ((0, 0), (1, 0)))
    def test_deserialization_rejects_duplicate_or_unsorted_entries(self, indices: tuple[int, int]) -> None:
        root = self.example_files("mixed")
        observation = self.application.observe_files(str(root), self.scan_policy())
        payload = observation.model_dump(mode="json")
        payload["entries"] = [payload["entries"][index] for index in indices]

        with pytest.raises(PipelineValidationError) as raised:
            FileObservation.model_validate_json(json.dumps(payload))

        assert raised.value.violation is PipelineViolation.NON_CANONICAL_FILE_ENTRIES

    @pytest.mark.parametrize("status", ("incomplete", "unsupported", "unobserved", "not_applicable"))
    def test_deserialization_rejects_non_complete_file_coverage(self, status: str) -> None:
        root = self.example_files("mixed")
        observation = self.application.observe_files(str(root), self.scan_policy())
        payload = observation.model_dump(mode="json")
        payload["coverage"] = {
            "status": status,
            "limitations": []
            if status == "not_applicable"
            else [{"kind": "unvisited_scope", "location": {"kind": "scope"}, "description": "Example limitation."}],
        }

        with pytest.raises(PipelineValidationError) as raised:
            FileObservation.model_validate_json(json.dumps(payload))

        assert raised.value.violation is PipelineViolation.INCOMPLETE_FILE_OBSERVATION

    @pytest.mark.parametrize("name", ("example_missing", "example\0invalid"))
    def test_invalid_roots_report_the_public_failure(self, name: str) -> None:
        root = str(self.workspace / name)

        with pytest.raises(InvalidSourceRootError) as raised:
            self.application.observe_files(root, self.scan_policy())

        assert raised.value.root == root
        assert raised.value.code is ModwireErrorCode.INVALID_SOURCE_ROOT

    @pytest.mark.parametrize("suffix", ("", "/example_child"))
    def test_a_file_cannot_be_used_as_a_root_or_ancestor(self, suffix: str) -> None:
        root = self.example_files("mixed")
        requested = str(root / "example.txt") + suffix

        with pytest.raises(InvalidSourceRootError) as raised:
            self.application.observe_files(requested, self.scan_policy())

        assert raised.value.root == requested

    def test_an_included_broken_alias_fails_instead_of_returning_partial_inventory(self) -> None:
        root = self.example_files("mixed")
        alias = root / "example_alias"
        alias.symlink_to(root / "example_missing")

        with pytest.raises(SourceAccessError) as raised:
            self.application.observe_files(str(root), self.scan_policy())

        assert raised.value.code is ModwireErrorCode.SOURCE_ACCESS
        assert raised.value.path == str(alias)
        assert raised.value.operation == "inspect"

    def test_file_inventory_recovers_after_a_symlink_loop(self) -> None:
        root = self.example_files("mixed")
        alias = self.workspace / "example_loop"
        alias.symlink_to(alias)
        with pytest.raises(SourceAccessError) as raised:
            self.application.observe_files(str(alias), self.scan_policy())
        assert raised.value.code is ModwireErrorCode.SOURCE_ACCESS
        assert raised.value.path == str(alias)
        assert raised.value.operation == "inspect"
        alias.unlink()
        alias.symlink_to(root, target_is_directory=True)
        assert (
            self.application.observe_files(str(alias), self.scan_policy()).coverage.status is InventoryStatus.COMPLETE
        )

    @pytest.mark.parametrize("operation", ("observe_sources", "generate_map"))
    def test_a_symlink_loop_root_reports_a_typed_failure_and_recovers(
        self, operation: str, native_source: NativeSource
    ) -> None:
        language = native_source.language
        name = native_source.path("example")
        root = self.project({name: native_source.valid.read_text()})
        alias = self.workspace / "example_loop"
        alias.symlink_to(alias)

        with pytest.raises(SourceAccessError) as raised:
            if operation == "observe_sources":
                self.application.observe_sources(language, str(alias), self.scan_policy())
            else:
                self.application.generate_map(language, str(alias), self.scan_policy())

        assert raised.value.code is ModwireErrorCode.SOURCE_ACCESS
        assert raised.value.path == str(alias)
        assert raised.value.operation == "inspect"
        alias.unlink()
        alias.symlink_to(root, target_is_directory=True)
        if operation == "observe_sources":
            (entry,) = self.application.observe_sources(language, str(alias), self.scan_policy()).entries
            assert entry.relative_path == name
        else:
            assert tuple(self.application.generate_map(language, str(alias), self.scan_policy()).extraction.files) == (
                name,
            )

    def test_an_unreadable_file_reports_a_read_failure(self) -> None:
        root = self.example_files("mixed")
        unreadable = root / "example.txt"
        unreadable.chmod(0)
        try:
            with pytest.raises(SourceAccessError) as raised:
                self.application.observe_files(str(root), self.scan_policy())
        finally:
            unreadable.chmod(0o644)

        assert raised.value.code is ModwireErrorCode.SOURCE_ACCESS
        assert raised.value.path == str(unreadable)
        assert raised.value.operation == "read"

    def test_an_unreadable_directory_reports_a_traversal_failure(self) -> None:
        root = self.project({})
        unreadable = root / "example_private"
        unreadable.mkdir()
        unreadable.chmod(0)
        try:
            with pytest.raises(SourceAccessError) as raised:
                self.application.observe_files(str(root), self.scan_policy())
        finally:
            unreadable.chmod(0o755)

        assert raised.value.code is ModwireErrorCode.SOURCE_ACCESS
        assert raised.value.operation == "walk"

    def test_returned_observations_entries_and_identities_are_immutable(self) -> None:
        root = self.example_files("mixed")
        observation = self.application.observe_files(str(root), self.scan_policy())
        identity = observation.identity()

        with pytest.raises(ValidationError, match="frozen_instance"):
            observation.files_excluded = 1
        with pytest.raises(ValidationError, match="frozen_instance"):
            observation.entries[0].relative_path = "example_changed"
        with pytest.raises(ValidationError, match="frozen_instance"):
            identity.digest = "0" * 64

        assert observation.identity() == identity

    def test_exclusions_precede_access_to_broken_aliases_and_private_directories(self) -> None:
        root = self.project({})
        (root / "example_alias").symlink_to(root / "example_missing")
        private = root / "example_private"
        private.mkdir()
        private.chmod(0)
        policy = self.configured_scan_policy(("example_alias", "example_private/**"), False)
        try:
            observation = self.application.observe_files(str(root), policy)
        finally:
            private.chmod(0o755)

        assert observation.entries == ()
        assert observation.coverage.status is InventoryStatus.COMPLETE
        assert observation.coverage.limitations == ()
        assert observation.files_excluded == 1
        assert observation.directories_pruned == 1
        assert observation.policy == policy

    def test_non_regular_files_do_not_become_entries(self) -> None:
        root = self.project({})
        os.mkfifo(root / "example_pipe")

        observation = self.application.observe_files(str(root), self.scan_policy())

        assert observation.entries == ()
        assert observation.coverage.status is InventoryStatus.COMPLETE

    @pytest.mark.parametrize("follow", (False, True))
    def test_directory_aliases_obey_the_requested_policy(self, follow: bool) -> None:
        external = self.example_files("mixed")
        root = self.project({})
        (root / "example_link").symlink_to(external, target_is_directory=True)

        observation = self.application.observe_files(str(root), self.configured_scan_policy((), follow))

        expected = tuple(f"example_link/{path.name}" for path in sorted(external.iterdir())) if follow else ()
        assert tuple(entry.relative_path for entry in observation.entries) == expected
        assert observation.coverage.status is InventoryStatus.COMPLETE

    def test_file_aliases_are_observed_even_when_directory_following_is_disabled(self) -> None:
        external = self.example_files("mixed")
        root = self.project({})
        (root / "example_alias").symlink_to(external / "example.txt")

        observation = self.application.observe_files(str(root), self.scan_policy())

        assert tuple(entry.relative_path for entry in observation.entries) == ("example_alias",)
        assert (
            observation.entries[0].content_digest == hashlib.sha256((external / "example.txt").read_bytes()).hexdigest()
        )

    def test_alias_choice_and_identity_do_not_depend_on_directory_creation_order(self) -> None:
        first = self.project({})
        second = self.project({})
        for root, alias_first in ((first, False), (second, True)):
            target = root / "example_z"
            alias = root / "example_a"
            if alias_first:
                alias.symlink_to(target, target_is_directory=True)
            target.mkdir()
            shutil.copyfile(
                self.repository / "tests/fixtures/file_observation/mixed/example.txt", target / "example.txt"
            )
            if not alias_first:
                alias.symlink_to(target, target_is_directory=True)
            (target / "example_cycle").symlink_to(root, target_is_directory=True)
        policy = self.configured_scan_policy((), True)

        left = self.application.observe_files(str(first), policy)
        right = self.application.observe_files(str(second), policy)

        assert tuple(entry.relative_path for entry in left.entries) == ("example_a/example.txt",)
        assert left.entries == right.entries
        assert left.identity() == right.identity()
        assert left.directories_pruned == right.directories_pruned == 2

    def test_entry_order_uses_relative_posix_paths(self) -> None:
        root = self.project({})
        source = self.repository / "tests/fixtures/file_observation/mixed/example.txt"
        for name in ("example/example.txt", "example.txt", "example-item.txt"):
            target = root / name
            target.parent.mkdir(exist_ok=True)
            shutil.copyfile(source, target)

        observation = self.application.observe_files(str(root), self.scan_policy())

        assert tuple(entry.relative_path for entry in observation.entries) == (
            "example-item.txt",
            "example.txt",
            "example/example.txt",
        )

    def test_identity_ignores_root_location_and_exclusion_counters(self) -> None:
        first = self.example_files("mixed")
        second = self.example_files("mixed")
        shutil.copyfile(second / "example.txt", second / "example_ignored.txt")
        (second / "example_ignored").mkdir()
        policy = self.configured_scan_policy(("example_ignored.txt", "example_ignored/**"), False)

        left = self.application.observe_files(str(first), policy)
        right = self.application.observe_files(str(second), policy)

        assert left.root != right.root
        assert left.files_excluded == left.directories_pruned == 0
        assert right.files_excluded == right.directories_pruned == 1
        assert left.entries == right.entries
        assert left.identity() == right.identity()

    def test_identity_includes_policy_even_when_the_selected_files_are_unchanged(self) -> None:
        root = self.example_files("mixed")
        before = self.application.observe_files(str(root), self.scan_policy())

        after = self.application.observe_files(str(root), self.configured_scan_policy(("example_absent/**",), True))

        assert before.entries == after.entries
        assert before.identity() != after.identity()

    def test_editing_an_excluded_file_preserves_the_observation_identity(self) -> None:
        root = self.example_files("mixed")
        policy = self.configured_scan_policy(("example.py",), False)
        before = self.application.observe_files(str(root), policy)
        shutil.copyfile(self.repository / "tests/fixtures/file_observation/changed/example.py", root / "example.py")

        after = self.application.observe_files(str(root), policy)

        assert all(entry.relative_path != "example.py" for entry in after.entries)
        assert before.entries == after.entries
        assert before.identity() == after.identity()

    def test_identity_tracks_additions_removals_and_renames(self) -> None:
        root = self.example_files("mixed")
        policy = self.scan_policy()
        before = self.application.observe_files(str(root), policy)
        added = root / "example_added.txt"
        shutil.copyfile(root / "example.txt", added)

        assert self.application.observe_files(str(root), policy).identity() != before.identity()

        added.unlink()
        assert self.application.observe_files(str(root), policy).identity() == before.identity()

        (root / "example.txt").rename(root / "example_renamed.txt")
        assert self.application.observe_files(str(root), policy).identity() != before.identity()

    def test_content_changes_beyond_the_first_buffer_change_the_digest_and_identity(self) -> None:
        root = self.example_files("mixed")
        policy = self.scan_policy()
        before = self.application.observe_files(str(root), policy)
        shutil.copyfile(self.repository / "tests/fixtures/file_observation/changed/example.bin", root / "example.bin")

        after = self.application.observe_files(str(root), policy)

        assert tuple(entry.relative_path for entry in before.entries) == tuple(
            entry.relative_path for entry in after.entries
        )
        assert before.identity() != after.identity()
        assert next(entry.content_digest for entry in after.entries if entry.relative_path == "example.bin") == (
            hashlib.sha256((root / "example.bin").read_bytes()).hexdigest()
        )

    def test_the_same_application_recovers_after_a_broken_alias_is_repaired(self) -> None:
        root = self.project({})
        target = root / "example.txt"
        (root / "example_alias").symlink_to(target)
        with pytest.raises(SourceAccessError):
            self.application.observe_files(str(root), self.scan_policy())

        shutil.copyfile(self.repository / "tests/fixtures/file_observation/mixed/example.txt", target)
        observation = self.application.observe_files(str(root), self.scan_policy())

        assert tuple(entry.relative_path for entry in observation.entries) == ("example.txt", "example_alias")
        assert observation.entries[0].content_digest == observation.entries[1].content_digest

    def test_an_empty_root_has_complete_empty_coverage_and_stable_identity(self) -> None:
        root = self.project({})

        first = self.application.observe_files(str(root), self.scan_policy())
        second = self.application.observe_files(str(root), self.scan_policy())

        assert first.entries == ()
        assert first.coverage.status is InventoryStatus.COMPLETE
        assert first.coverage.limitations == ()
        assert first.files_excluded == first.directories_pruned == 0
        assert first.identity() == second.identity()

    def test_mixed_files_are_observed_with_exact_byte_digests(self) -> None:
        root = self.example_files("mixed")

        observation = self.application.observe_files(str(root), self.scan_policy())

        assert observation.root == str(root.resolve())
        assert observation.schema_version == "modwire.file-observation.v1"
        assert observation.identity().schema_version == observation.schema_version
        assert observation.identity().digest_algorithm == "sha256"
        assert len(observation.identity().digest) == 64
        assert tuple(entry.relative_path for entry in observation.entries) == (
            "example.bin",
            "example.json.jinja",
            "example.md.jinja",
            "example.py",
            "example.txt",
            "example_empty",
        )
        assert {entry.relative_path: entry.content_digest for entry in observation.entries} == {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in root.iterdir()
        }
        restored = FileObservation.model_validate_json(observation.model_dump_json())
        assert restored == observation
        assert restored.identity() == observation.identity()

    def test_observation_needs_neither_valid_source_syntax_nor_a_language_runtime(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        root = self.example_files("invalid")
        monkeypatch.setenv("PATH", "")

        observation = self.application.observe_files(str(root), self.scan_policy())

        assert tuple(entry.relative_path for entry in observation.entries) == ("example.py",)
        assert observation.coverage.status is InventoryStatus.COMPLETE

    def test_language_selected_observation_and_extraction_preserve_their_source_subset(
        self, native_source: NativeSource
    ) -> None:
        root = self.example_files("mixed")
        for language in self.application.supported_languages():
            directory = self.repository / "tests/fixtures/extraction_lifecycle" / language / "valid"
            shutil.copytree(directory, root, dirs_exist_ok=True)
        policy = self.scan_policy()

        files = self.application.observe_files(str(root), policy)
        sources = self.application.observe_sources(native_source.language, str(root), policy)
        code_map = self.application.generate_map(native_source.language, str(root), policy)

        assert tuple(entry.relative_path for entry in sources.entries) == (native_source.valid.name,)
        assert tuple(map(str, code_map.extraction.files)) == (native_source.valid.name,)
        assert code_map.extraction.manifest == sources.manifest
        assert sources.entries[0].content_digest == next(
            entry.content_digest for entry in files.entries if entry.relative_path == native_source.valid.name
        )
