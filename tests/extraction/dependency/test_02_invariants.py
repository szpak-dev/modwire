from ..base_test import ExtractionTestCase


class TestDependencyInvariants(ExtractionTestCase):
    def test_bare_import_does_not_bind_to_an_unrelated_nested_basename(self) -> None:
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

    def test_registered_top_level_module_keeps_its_exact_identity(self) -> None:
        result = self.extract(
            self.fixture_files(
                "behavioral/extraction/dependency/02_invariants/registered_top_level_module_keeps_its_exact_identity"
            )
        )
        source = result.source_file("example.py")

        assert source is not None
        assert [(item.resolution, item.target_file_id) for item in source.file.imports] == [("resolved", "types.py")]

    def test_exact_module_and_package_identities_win_over_suffix_candidates(self) -> None:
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

    def test_exact_module_identity_wins_over_duplicate_suffix(self) -> None:
        result = self.extract(
            self.fixture_files(
                "behavioral/extraction/dependency/02_invariants/exact_module_identity_wins_over_duplicate_suffix"
            )
        )
        edge = result.dependency_edges().first().edge
        assert edge.resolution == "resolved"
        assert edge.to_id == "example_first/example_package/example_value.py"
        assert result.tracked_dependency_edges().count() == 1

    def test_repository_root_package_aliases_win_over_duplicate_module_suffixes(self) -> None:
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

    def test_genuinely_ambiguous_module_suffix_does_not_choose_an_arbitrary_target(self) -> None:
        result = self.extract(
            self.fixture_files(
                "behavioral/extraction/dependency/02_invariants/genuinely_ambiguous_module_suffix_does_not_choose_an_arbitrary_target"
            )
        )
        edge = result.dependency_edges().first().edge
        assert edge.resolution == "unresolved"
        assert edge.to_id is None
        assert not result.tracked_dependency_edges().all()

    def test_resolves_imports_between_supplied_sources(self) -> None:
        result = self.extract(
            self.fixture_files(
                "behavioral/extraction/dependency/02_invariants/resolves_imports_between_supplied_sources"
            )
        )
        edges = result.tracked_dependency_edges().all()
        assert len(edges) == 1
        assert edges[0].edge.to_id == "example_package/example_value.py"
        assert edges[0].edge.resolution == "resolved"

    def test_resolves_exported_symbol_without_matching_the_exporting_module(self) -> None:
        result = self.extract(
            self.fixture_files(
                "behavioral/extraction/dependency/02_invariants/resolves_exported_symbol_without_matching_the_exporting_module"
            )
        )
        edge = result.tracked_dependency_edges().first().edge
        assert edge.to_id == "example_package/example_value.py"
        assert edge.resolution == "resolved"

    def test_external_import_has_no_tracked_target(self) -> None:
        result = self.extract(
            self.fixture_files("behavioral/extraction/dependency/02_invariants/external_import_has_no_tracked_target")
        )
        edge = result.external_dependency_edges().first().edge
        assert edge.specifier == "json"
        assert edge.resolution == "external"
        assert edge.to_id is None

    def test_unresolved_relative_import_remains_queryable(self) -> None:
        result = self.extract(
            self.fixture_files(
                "behavioral/extraction/dependency/02_invariants/unresolved_relative_import_remains_queryable"
            )
        )
        edge = result.dependency_edges().first().edge
        assert edge.resolution == "unresolved"
        assert edge.to_id is None
