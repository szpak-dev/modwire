import shutil
from pathlib import Path

from modwire.application import SourceBindingKind, SourceTypeKind, SourceUnresolvedReason

from ...support.native_source import NativeSource
from ..base_test import ExtractionTestCase


class TestDependencyInvariants(ExtractionTestCase):
    def test_import_identity_tracks_the_exact_provider_and_keeps_external_targets_separate(
        self, native_source: NativeSource
    ) -> None:
        language = native_source.language
        fixtures = self.repository / "tests/fixtures"
        sources = fixtures / "code_map/reference_shop/languages" / language
        payments = Path("src/commerce/payments")
        shutil.copytree(sources / payments, self.workspace / payments)
        shutil.copytree(
            fixtures / "implementation_manifest" / language / "dependencies/src", self.workspace / "external"
        )
        (provider,) = (self.workspace / payments / "domain/model").glob(f"*{native_source.suffix}")
        target = provider.relative_to(self.workspace).as_posix()
        external_name = {
            "python": "json",
            "typescript": "node:path",
            "php": "DateTimeImmutable",
            "java": "java.util.List",
            "ruby": "json",
        }[language]
        original = self.application.generate_queryable_map(language, self.workspace, self.scan_policy())
        (local,) = original.tracked_dependency_edges().all()
        (external,) = original.external_dependency_edges().all()
        assert local.edge.resolution == "resolved"
        assert local.edge.to_id == target
        assert (external.edge.specifier, external.edge.to_id) == (external_name, None)
        provider.unlink()
        missing = self.application.generate_queryable_map(language, self.workspace, self.scan_policy())
        assert not missing.tracked_dependency_edges().all()
        (edge,) = [
            item.edge for item in missing.dependency_edges().all() if item.edge.specifier == local.edge.specifier
        ]
        assert edge.to_id is None
        assert edge.resolution == ("unresolved" if language in ("typescript", "ruby") else "external")
        shutil.copyfile(sources / target, provider)
        repaired = self.application.generate_queryable_map(language, self.workspace, self.scan_policy())
        assert repaired.code_map == original.code_map

    def test_bare_import_does_not_bind_to_an_unrelated_nested_basename(self, native_source: NativeSource) -> None:
        if native_source.language != "python":
            self.assert_native_import(native_source, "suffix")
            return
        result = self.extract(
            self.fixture_files(
                "behavioral/extraction/dependency/02_invariants/bare_import_does_not_bind_to_an_unrelated_nested_basename"
            )
        )
        source = result.source_file("example.py")

        assert source is not None
        assert {str(item.path): (item.resolution, item.target_file_id) for item in source.file.imports} == {
            "types": ("external", None),
            "example_package.local": ("resolved", "src/example_package/local.py"),
            "custom": ("resolved", "custom.py"),
        }

    def test_registered_top_level_module_keeps_its_exact_identity(self, native_source: NativeSource) -> None:
        if native_source.language != "python":
            self.assert_native_import(native_source, "local")
            return
        result = self.extract(
            self.fixture_files(
                "behavioral/extraction/dependency/02_invariants/registered_top_level_module_keeps_its_exact_identity"
            )
        )
        source = result.source_file("example.py")

        assert source is not None
        assert [(item.resolution, item.target_file_id) for item in source.file.imports] == [("resolved", "types.py")]

    def test_exact_module_and_package_identities_win_over_suffix_candidates(self, native_source: NativeSource) -> None:
        if native_source.language != "python":
            self.assert_native_import(native_source, "suffix")
            return
        result = self.extract(
            self.fixture_files(
                "behavioral/extraction/dependency/02_invariants/exact_module_and_package_identities_win_over_suffix_candidates"
            )
        )
        edges = {
            str(item.edge.specifier): (item.edge.resolution, item.edge.to_id)
            for item in result.outgoing_dependencies("example/widgets/api/controllers.py").all()
        }
        assert edges == {
            "...security.adapters.http": ("resolved", "example/security/adapters/http/__init__.py"),
            "..services": ("resolved", "example/widgets/services/__init__.py"),
            "..services.approvals": (
                "resolved",
                "example/widgets/services/approvals/__init__.py",
            ),
            "..services.audit.model": (
                "resolved",
                "example/widgets/services/audit/model.py",
            ),
            "..services.facade": ("resolved", "example/widgets/services/facade.py"),
        }

    def test_exact_module_identity_wins_over_duplicate_suffix(self, native_source: NativeSource) -> None:
        if native_source.language != "python":
            self.assert_native_import(native_source, "suffix")
            return
        result = self.extract(
            self.fixture_files(
                "behavioral/extraction/dependency/02_invariants/exact_module_identity_wins_over_duplicate_suffix"
            )
        )
        edge = result.dependency_edges().first().edge
        assert edge.resolution == "resolved"
        assert edge.to_id == "example_first/example_package/example_value.py"
        assert result.tracked_dependency_edges().count() == 1

    def test_repository_root_package_aliases_win_over_duplicate_module_suffixes(
        self, native_source: NativeSource
    ) -> None:
        if native_source.language != "python":
            self.assert_native_import(native_source, "suffix")
            return
        result = self.extract(
            self.fixture_files(
                "behavioral/extraction/dependency/02_invariants/repository_root_package_aliases_win_over_duplicate_module_suffixes"
            )
        )
        edges = {
            str(item.edge.specifier): (item.edge.resolution, item.edge.to_id)
            for item in result.outgoing_dependencies("src/example/projects/consumer.py").all()
        }
        assert edges == {
            "example.diagrams.services.facade": (
                "resolved",
                "src/example/diagrams/services/facade.py",
            ),
            "example.shared.services.facade": (
                "resolved",
                "src/example/shared/services/facade.py",
            ),
        }

    def test_genuinely_ambiguous_module_suffix_does_not_choose_an_arbitrary_target(
        self, native_source: NativeSource
    ) -> None:
        if native_source.language != "python":
            self.assert_native_import(native_source, "ambiguous")
            return
        result = self.extract(
            self.fixture_files(
                "behavioral/extraction/dependency/02_invariants/genuinely_ambiguous_module_suffix_does_not_choose_an_arbitrary_target"
            )
        )
        edge = result.dependency_edges().first().edge
        assert edge.resolution == "unresolved"
        assert edge.to_id is None
        assert not result.tracked_dependency_edges().all()

    def test_resolves_imports_between_supplied_sources(self, native_source: NativeSource) -> None:
        if native_source.language != "python":
            self.assert_native_import(native_source, "local")
            return
        result = self.extract(
            self.fixture_files(
                "behavioral/extraction/dependency/02_invariants/resolves_imports_between_supplied_sources"
            )
        )
        edges = result.tracked_dependency_edges().all()
        assert len(edges) == 1
        assert edges[0].edge.to_id == "example_package/example_value.py"
        assert edges[0].edge.resolution == "resolved"

    def test_resolves_exported_symbol_without_matching_the_exporting_module(self, native_source: NativeSource) -> None:
        if native_source.language != "python":
            self.assert_native_import(native_source, "local")
            return
        result = self.extract(
            self.fixture_files(
                "behavioral/extraction/dependency/02_invariants/resolves_exported_symbol_without_matching_the_exporting_module"
            )
        )
        edge = result.tracked_dependency_edges().first().edge
        assert edge.to_id == "example_package/example_value.py"
        assert edge.resolution == "resolved"

    def test_external_import_has_no_tracked_target(self, native_source: NativeSource) -> None:
        if native_source.language != "python":
            self.assert_native_import(native_source, "external")
            return
        result = self.extract(
            self.fixture_files("behavioral/extraction/dependency/02_invariants/external_import_has_no_tracked_target")
        )
        edge = result.external_dependency_edges().first().edge
        assert edge.specifier == "json"
        assert edge.resolution == "external"
        assert edge.to_id is None

    def test_unresolved_relative_import_remains_queryable(self, native_source: NativeSource) -> None:
        if native_source.language != "python":
            self.assert_native_import(native_source, "missing")
            return
        result = self.extract(
            self.fixture_files(
                "behavioral/extraction/dependency/02_invariants/unresolved_relative_import_remains_queryable"
            )
        )
        edge = result.dependency_edges().first().edge
        assert edge.resolution == "unresolved"
        assert edge.to_id is None

    def assert_native_import(self, native_source: NativeSource, scenario: str) -> None:
        language = native_source.language
        fixtures = self.repository / "tests/fixtures"
        root = fixtures / "code_map/reference_shop/languages" / language
        payments = Path("src/commerce/payments")
        (provider,) = (root / payments / "domain/model").glob(f"*{native_source.suffix}")
        (consumer,) = (root / payments / "application/actions").glob(f"*{native_source.suffix}")
        files = {consumer.relative_to(root).as_posix(): consumer.read_text()}
        target = provider.relative_to(root).as_posix()
        if scenario == "external":
            root = fixtures / "implementation_manifest" / language / "dependencies"
            result = self.application.generate_queryable_map(language, root, self.scan_policy())
            (edge,) = result.external_dependency_edges().all()
            assert edge.edge.to_id is None and not result.tracked_dependency_edges().all()
            return
        if scenario == "ambiguous":
            candidates = {f"{prefix}/{target}": provider.read_text() for prefix in ("example_first", "example_second")}
            named = language in ("java", "php")
            for path, text in candidates.items():
                alone = self.application.generate_map(language, self.project({**files, path: text}), self.scan_policy())
                (single,) = alone.dependency_graph.edges
                assert (single.to_id, single.resolution.value) == (path, "resolved")
            combined = self.application.generate_map(
                language, self.project({**files, **candidates}), self.scan_policy()
            )
            (conflict,) = combined.dependency_graph.edges
            assert conflict.to_id is None and conflict.resolution.value == "unresolved"
            if named:
                source = combined.extraction.files[consumer.relative_to(root).as_posix()]
                form = source.declarations[0].methods[0].parameters[0].type.root.form
                assert form.kind is SourceTypeKind.NAMED and form.name == "Payment"
                assert form.target.kind is SourceBindingKind.UNRESOLVED
                assert form.target.reason is SourceUnresolvedReason.AMBIGUOUS
            else:
                exact = self.application.generate_map(
                    language, self.project({**files, **candidates, target: provider.read_text()}), self.scan_policy()
                )
                (selected,) = exact.dependency_graph.edges
                assert (selected.to_id, selected.resolution.value) == (target, "resolved")
            return
        if scenario != "missing":
            files[target] = provider.read_text()
        if scenario == "suffix":
            for prefix in ("example_first", "example_second"):
                files[f"{prefix}/{provider.name}"] = native_source.valid.read_text()
        result = self.application.generate_queryable_map(language, self.project(files), self.scan_policy())
        (edge,) = result.dependency_edges().all()
        if scenario == "missing":
            assert edge.edge.to_id is None
            assert edge.edge.resolution == ("unresolved" if language in ("typescript", "ruby") else "external")
        else:
            assert edge.edge.to_id == target
            assert edge.edge.resolution == "resolved"
