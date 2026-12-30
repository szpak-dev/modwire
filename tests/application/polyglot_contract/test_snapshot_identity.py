import shutil

import pytest

from modwire.application import (
    DeclarationFamily,
)

from ...support.code_map_fixture.language_capability_matrix.values.names.language_id import LanguageId
from .base import PolyglotContractCase


class TestSnapshotIdentity(PolyglotContractCase):
    @pytest.mark.parametrize("language", ("python", "typescript", "php", "java", "ruby"))
    def test_snapshot_identity_distinguishes_unchanged_unrelated_and_shifted_sources(self, language: str) -> None:
        binding = self.structural_binding(language)
        root = self.copy_structural_sources()
        policy = self.contract.binding_policy(binding)
        original = self.application.generate_map(language, str(root), policy)
        repeated = self.application.generate_map(language, str(root), policy)
        assert original.extraction.files == repeated.extraction.files

        unrelated = self.repository / self.contract.matrix.languages[LanguageId(language)].contract.manifests.root.value
        shutil.copytree(unrelated / "no_calls", root / "unrelated")
        augmented = self.application.generate_map(language, str(root), policy)
        assert augmented.extraction.files_found > original.extraction.files_found
        assert all(augmented.extraction.files[key] == source for key, source in original.extraction.files.items())

        for key in original.extraction.files:
            shutil.copyfile(self.repository / "tests/fixtures/identity_edits/shifted" / key, root / key)
        shifted = self.application.generate_map(language, str(root), policy)
        for key, before in original.extraction.files.items():
            after = shifted.extraction.files[key]
            before_ids = tuple(identity for identity, _ in before.declaration_placements())
            after_ids = tuple(identity for identity, _ in after.declaration_placements())
            before_unresolved = {item.declaration_id for item in before.unresolved_methods}
            after_unresolved = {item.declaration_id for item in after.unresolved_methods}
            assert before_ids and set(before_ids).isdisjoint(after_ids)
            assert tuple(item.family for item in before_ids) == tuple(item.family for item in after_ids)
            assert tuple(
                item.qualified_name
                for item in before_ids
                if item.family not in (DeclarationFamily.CALLABLE, DeclarationFamily.SIGNATURE)
                and "<anonymous>" not in item.qualified_name
                and item not in before_unresolved
            ) == tuple(
                item.qualified_name
                for item in after_ids
                if item.family not in (DeclarationFamily.CALLABLE, DeclarationFamily.SIGNATURE)
                and "<anonymous>" not in item.qualified_name
                and item not in after_unresolved
            )
            assert tuple(item.name for item in before.unresolved_methods) == tuple(
                item.name for item in after.unresolved_methods
            )
            assert tuple(item.line_start + 1 for item in before.canonical_callables()) == tuple(
                item.line_start for item in after.canonical_callables()
            )
            assert tuple(
                (signature.kind, signature.line_start + 1, signature.line_end + 1)
                for declaration in before.declarations
                for signature in declaration.signatures
            ) == tuple(
                (signature.kind, signature.line_start, signature.line_end)
                for declaration in after.declarations
                for signature in declaration.signatures
            )

    @pytest.mark.parametrize("language", ("python", "typescript", "php", "java", "ruby"))
    @pytest.mark.parametrize("variant", ("inserted", "reordered"))
    def test_method_edits_do_not_claim_cross_revision_identity(self, language: str, variant: str) -> None:
        if language in ("python", "php", "ruby"):
            edits = self.repository / "tests/fixtures/identity_edits/distinct_methods" / language
            root = self.workspace / "src"
            shutil.copytree(edits / "before", root)
            before = self.application.generate_map(language, root, self.scan_policy())
            shutil.copytree(edits / variant, root, dirs_exist_ok=True)
            after = self.application.generate_map(language, root, self.scan_policy())
            (first,) = before.extraction.files.values()
            (second,) = after.extraction.files.values()
            original = first.declarations[0].methods
            changed = second.declarations[0].methods
            assert tuple(item.name for item in original) == ("example_first", "example_second")
            names = (
                ("example_added", "example_first", "example_second")
                if variant == "inserted"
                else ("example_second", "example_first")
            )
            assert tuple(item.name for item in changed) == names
            assert len({item.declaration_id for item in changed}) == len(names)
            assert {item.declaration_id for item in original}.isdisjoint(item.declaration_id for item in changed)
            assert all(item.overload.membership_kind.value == "standalone" for item in (*original, *changed))
            return
        root = self.copy_structural_sources()
        binding = self.structural_binding(language)
        before = self.application.generate_map(language, str(root), self.contract.binding_policy(binding))
        shutil.copytree(
            self.repository / "tests/fixtures/identity_edits" / variant / language, root / language, dirs_exist_ok=True
        )
        after = self.application.generate_map(language, str(root), self.contract.binding_policy(binding))
        original = tuple(
            method
            for source in before.extraction.files.values()
            for method in source.canonical_callables()
            if method.qualified_name.endswith("ExampleOwner.exampleMethod")
        )
        changed = tuple(
            method
            for source in after.extraction.files.values()
            for method in source.canonical_callables()
            if method.qualified_name.endswith("ExampleOwner.exampleMethod")
        )
        assert len(changed) == len(original) + (1 if variant == "inserted" else 0)
        assert len({item.declaration_id for item in changed}) == len(changed)
        assert {item.declaration_id for item in original}.isdisjoint(item.declaration_id for item in changed)
        if variant == "reordered":
            assert original[0].parameters == changed[1].parameters
            assert original[1].parameters == changed[0].parameters
