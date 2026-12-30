import pytest
from pydantic import ValidationError

from modwire.application import SourceManifestIdentity

from ..support.native_source import NativeSource
from .base_test import ApplicationTestCase


class TestSourceManifestIdentity(ApplicationTestCase):
    def test_current_identity_matches_the_observed_manifest_and_tracks_content_changes(
        self, native_source: NativeSource
    ) -> None:
        source_path = native_source.path("src/example")
        root = self.project({source_path: native_source.before.read_text()})
        policy = self.scan_policy()
        code_map = self.application.generate_map(native_source.language, root, policy)
        format = self.application.implementation_manifest_formats()[0]
        manifest = self.application.read_implementation_manifest(
            self.application.implementation_manifest(code_map, format)
        )

        identity = self.application.source_manifest_identity(native_source.language, root, policy)

        assert identity.digest_algorithm == manifest.source_manifest.digest_algorithm
        assert identity.digest == manifest.source_manifest.digest

        (root / source_path).write_text(native_source.after.read_text(), encoding="utf-8")

        assert self.application.source_manifest_identity(native_source.language, root, policy) != identity

    def test_added_source_changes_the_current_identity(self, native_source: NativeSource) -> None:
        root = self.project({native_source.path("src/example"): native_source.before.read_text()})
        before = self.application.source_manifest_identity(native_source.language, root, self.scan_policy())

        (root / native_source.path("src/added")).write_text(native_source.after.read_text(), encoding="utf-8")

        assert self.application.source_manifest_identity(native_source.language, root, self.scan_policy()) != before

    def test_removed_source_changes_the_current_identity(self, native_source: NativeSource) -> None:
        root = self.project(
            {
                native_source.path("src/example"): native_source.before.read_text(),
                native_source.path("src/removed"): native_source.before.read_text(),
            }
        )
        before = self.application.source_manifest_identity(native_source.language, root, self.scan_policy())

        (root / native_source.path("src/removed")).unlink()

        assert self.application.source_manifest_identity(native_source.language, root, self.scan_policy()) != before

    def test_renamed_source_changes_the_current_identity(self, native_source: NativeSource) -> None:
        root = self.project({native_source.path("src/example"): native_source.before.read_text()})
        before = self.application.source_manifest_identity(native_source.language, root, self.scan_policy())

        (root / native_source.path("src/example")).rename(root / native_source.path("src/renamed"))

        assert self.application.source_manifest_identity(native_source.language, root, self.scan_policy()) != before

    def test_excluded_source_changes_the_current_identity(self, native_source: NativeSource) -> None:
        root = self.project(
            {
                native_source.path("src/example"): native_source.before.read_text(),
                native_source.path("src/excluded"): native_source.before.read_text(),
            }
        )
        before = self.application.source_manifest_identity(native_source.language, root, self.scan_policy())
        policy = self.configured_scan_policy((native_source.path("src/excluded"),), False)

        after = self.application.source_manifest_identity(native_source.language, root, policy)

        assert after != before

    def test_change_beneath_an_excluded_directory_does_not_change_the_identity(
        self, native_source: NativeSource
    ) -> None:
        root = self.project(
            {
                native_source.path("generated/example"): native_source.before.read_text(),
                native_source.path("src/example"): native_source.before.read_text(),
            }
        )
        policy = self.configured_scan_policy(("generated/**",), False)
        before = self.application.source_manifest_identity(native_source.language, root, policy)

        (root / native_source.path("generated/example")).write_text(native_source.after.read_text(), encoding="utf-8")

        assert self.application.source_manifest_identity(native_source.language, root, policy) == before

    def test_invalid_source_syntax_does_not_invoke_the_parser(self, native_source: NativeSource) -> None:
        root = self.project({native_source.path("src/example"): native_source.invalid.read_text()})

        identity = self.application.source_manifest_identity(native_source.language, root, self.scan_policy())

        assert identity.digest_algorithm == "sha256"
        assert len(identity.digest) == 64

    def test_identity_is_immutable(self, native_source: NativeSource) -> None:
        root = self.project({native_source.path("src/example"): native_source.before.read_text()})
        identity = self.application.source_manifest_identity(native_source.language, root, self.scan_policy())

        with pytest.raises(ValidationError, match="frozen_instance"):
            identity.digest = "0" * 64

    def test_identity_rejects_an_invalid_digest(self) -> None:
        with pytest.raises(ValidationError):
            SourceManifestIdentity(digest_algorithm="sha256", digest="invalid")

    def test_identity_uses_the_exact_requested_root(self, native_source: NativeSource) -> None:
        first = self.project({native_source.path("src/example"): native_source.before.read_text()})
        second = self.project({native_source.path("src/example"): native_source.after.read_text()})

        first_identity = self.application.source_manifest_identity(native_source.language, first, self.scan_policy())
        second_identity = self.application.source_manifest_identity(native_source.language, second, self.scan_policy())

        assert first_identity != second_identity
