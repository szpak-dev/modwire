from modwire.application import (
    CodeMap,
)

from ...support.code_map_fixture.language_capability_matrix.oracle.scenario_kind import ScenarioKind
from .base import PolyglotContractCase


class TestCoverage(PolyglotContractCase):
    def test_every_capability_and_relationship_claim_matches_public_extraction(self) -> None:
        extracted: dict[tuple[str, str], CodeMap] = {}

        for language, binding in self.contract.scenario_bindings():
            if self.contract.matrix.catalog.expected[binding.scenario].root.kind is ScenarioKind.SOURCE_FACTS:
                continue
            key = (language.value, binding.fixture.root.value.as_posix())
            extracted[key] = self.application.generate_map(
                language.value,
                str(self.contract.binding_root(binding)),
                self.contract.binding_policy(binding),
            )
            assert all(
                result.satisfied
                for result in self.contract.evaluate_binding(self.application, language, extracted[key], binding)
            ), f"{language.value}:{binding.scenario.value}"

        for language, scenario in self.contract.scenario_cases():
            key = (
                language.value,
                self.contract.fixture_root(language, scenario.fixture).relative_to(self.repository).as_posix(),
            )
            if key not in extracted:
                extracted[key] = self.application.generate_map(
                    language.value,
                    str(self.contract.fixture_root(language, scenario.fixture)),
                    self.scan_policy(),
                )
            results = self.contract.evaluate_scenario(extracted[key], scenario)
            for claim, result in zip(scenario.claims, results, strict=True):
                assert result.satisfied, f"{language.value}:{scenario.name.value}:{claim.model_dump_json()}"

    def test_every_published_producer_matches_the_registered_language_contract(self) -> None:
        extracted = {
            language: self.application.generate_map(
                language.value,
                str(self.repository / projection.fixture.root.value),
                self.configured_scan_policy(("ignored/**",), False),
            )
            for language, projection in self.contract.projection_cases()
        }

        for language, code_map in extracted.items():
            assert self.contract.evaluate_producer(self.application, language, code_map).satisfied, language.value

    def test_every_language_exactly_projects_to_the_common_reference_code_map(self) -> None:
        for language, projection in self.contract.projection_cases():
            actual = self.application.generate_map(
                language.value,
                str(self.repository / projection.fixture.root.value),
                self.configured_scan_policy(("ignored/**",), False),
            )

            assert (
                self.contract.project_reference(self.application, actual, projection)
                == self.contract.matrix.reference_code_map
            ), language.value
