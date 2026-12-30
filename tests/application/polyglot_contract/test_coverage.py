from collections.abc import Callable

import pytest

from modwire.application import CodeMap, ScanPolicy

from ...support.code_map_fixture.discrepancy import Discrepancy
from ...support.code_map_fixture.fixture_contract_error import FixtureContractError
from ...support.code_map_fixture.language_capability_matrix.oracle.scenario_kind import ScenarioKind
from ...support.code_map_fixture.language_capability_matrix.values.enums.observation_kind import ObservationKind
from ...support.code_map_fixture.language_capability_matrix.values.names.qualified_name import QualifiedName
from .base import PolyglotContractCase


class TestCoverage(PolyglotContractCase):
    def test_every_capability_and_relationship_claim_matches_public_extraction(
        self, matrix_scan: Callable[[str, str, ScanPolicy], CodeMap]
    ) -> None:
        extracted: dict[tuple[str, str], CodeMap] = {}

        for language, binding in self.contract.scenario_bindings():
            if self.contract.matrix.catalog.expected[binding.scenario].root.kind is ScenarioKind.SOURCE_FACTS:
                continue
            key = (language.value, binding.fixture.root.value.as_posix())
            extracted[key] = matrix_scan(
                language.value,
                str(self.contract.binding_root(binding)),
                self.contract.binding_policy(binding),
            )
            assert all(
                result.satisfied
                for result in self.contract.evaluate_binding(self.application, language, extracted[key], binding)
            ), f"{language.value}:{binding.scenario.value}"

        attacked_languages = set()
        for language, scenario in self.contract.scenario_cases():
            key = (
                language.value,
                self.contract.fixture_root(language, scenario.fixture).relative_to(self.repository).as_posix(),
            )
            if key not in extracted:
                extracted[key] = matrix_scan(
                    language.value,
                    str(self.contract.fixture_root(language, scenario.fixture)),
                    self.scan_policy(),
                )
            results = self.contract.evaluate_scenario(extracted[key], scenario)
            for claim, result in zip(scenario.claims, results, strict=True):
                assert result.satisfied, f"{language.value}:{scenario.name.value}:{claim.model_dump_json()}"

                observation = claim.root.observation
                if observation.root.kind is ObservationKind.SPAN_OWNER:
                    unknown = observation.root.model_copy(update={"owner": QualifiedName("ExampleNeverDeclared")})
                    changed = claim.root.model_copy(
                        update={"observation": observation.model_copy(update={"root": unknown})}
                    )
                    attacked = scenario.model_copy(update={"claims": (claim.model_copy(update={"root": changed}),)})
                    (finding,) = self.contract.evaluate_scenario(extracted[key], attacked)
                    assert finding.discrepancies == (Discrepancy.INVALID_EVIDENCE,)
                    attacked_languages.add(language.value)
        assert attacked_languages == set(self.application.supported_languages())

    def test_every_published_producer_matches_the_registered_language_contract(
        self, matrix_scan: Callable[[str, str, ScanPolicy], CodeMap]
    ) -> None:
        extracted = {
            language: matrix_scan(
                language.value,
                str(self.repository / projection.fixture.root.value),
                self.configured_scan_policy(("ignored/**",), False),
            )
            for language, projection in self.contract.projection_cases()
        }

        for language, code_map in extracted.items():
            assert self.contract.evaluate_producer(self.application, language, code_map).satisfied, language.value

    def test_every_language_exactly_projects_to_the_common_reference_code_map(
        self, matrix_scan: Callable[[str, str, ScanPolicy], CodeMap]
    ) -> None:
        for language, projection in self.contract.projection_cases():
            actual = matrix_scan(
                language.value,
                str(self.repository / projection.fixture.root.value),
                self.configured_scan_policy(("ignored/**",), False),
            )

            assert (
                self.contract.project_reference(self.application, actual, projection)
                == self.contract.matrix.reference_code_map
            ), language.value

            graph = actual.dependency_graph
            external = next(item for item in graph.edges if item.to_id is None)
            files = dict(actual.extraction.files)
            source = files[external.from_id]
            files[external.from_id] = source.model_copy(
                update={
                    "imports": tuple(
                        item.model_copy(update={"path": "example_wrong"}) if item.target_file_id is None else item
                        for item in source.imports
                    )
                }
            )
            changed = actual.extraction.model_copy(update={"files": files})
            wrong = tuple(
                item.model_copy(update={"specifier": "example_wrong"}) if item == external else item
                for item in graph.edges
            )
            for edges, extraction in (
                (wrong, changed),
                (graph.edges, changed),
                (graph.edges[1:], actual.extraction),
                ((*graph.edges, external), actual.extraction),
            ):
                attacked = actual.model_copy(
                    update={"dependency_graph": graph.model_copy(update={"edges": edges}), "extraction": extraction}
                )
                assert not projection.matches_dependencies(attacked)
                with pytest.raises(FixtureContractError):
                    self.contract.project_reference(self.application, attacked, projection)
