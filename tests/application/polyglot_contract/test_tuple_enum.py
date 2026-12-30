import shutil
from collections.abc import Callable

import pytest

from modwire.application import CodeMap, ScanPolicy

from ...support.code_map_fixture.fixture_contract import PolyglotFixtureContract
from ...support.code_map_fixture.fixture_contract_error import FixtureContractError
from ...support.code_map_fixture.language_capability_matrix.oracle.scenario_kind import ScenarioKind
from ...support.code_map_fixture.language_capability_matrix.values.names.identifier import Identifier
from ...support.code_map_fixture.language_capability_matrix.values.names.language_id import LanguageId
from ...support.code_map_fixture.language_capability_matrix.values.names.scenario_id import ScenarioId
from .base import PolyglotContractCase


class TestTupleEnum(PolyglotContractCase):
    def test_tuple_enum_features_require_every_language_and_bound_evidence(self) -> None:
        self.copy_contract_documents()
        path = self.workspace / "language-capabilities/scenarios/tuple-enum/scenario.yaml"
        original = path.read_text()
        ruby = (
            ',\n      "ruby": {\n'
            '        "applicable": false,\n'
            '        "reason": "ruby has no native enum declaration; '
            'ordinary values must not acquire that interpretation.",\n'
            '        "evidence": []\n'
            "      }"
        )
        assert original.count(ruby) == 1
        for selected, replacement in (
            (ruby, ""),
            ('"tuple-enum"', '"structural"'),
            (ruby, ruby.replace('"evidence": []', '"evidence": ["tuple-enum"]')),
        ):
            assert selected in original
            path.write_text(original.replace(selected, replacement))
            with pytest.raises(FixtureContractError):
                PolyglotFixtureContract(self.workspace)
            path.write_text(original)
            PolyglotFixtureContract(self.workspace)

    @pytest.mark.parametrize(
        "language, variant, subject",
        (
            ("python", "backing", "EXAMPLE_NONE:type evidence"),
            ("python", "tuple", "example_fixed"),
            ("typescript", "backing", "EXAMPLE_STRING:type evidence"),
            ("typescript", "tuple", "example_fixed"),
            ("php", "backing", "EXAMPLE_STRING:type evidence"),
            ("java", "membership", "C04:properties"),
            ("ruby", "ordinary", "C04:properties"),
        ),
    )
    def test_tuple_enum_matrix_rejects_source_semantic_changes_and_recovers(
        self, language: str, variant: str, subject: str
    ) -> None:
        binding = next(
            binding
            for candidate, binding in self.contract.scenario_bindings()
            if candidate.value == language and binding.scenario == ScenarioId("tuple-enum")
        )
        root = self.workspace / "example"
        shutil.copytree(self.contract.binding_root(binding), root)
        source = root / binding.fixture.sources[0].value
        content = source.read_text()
        mutation = self.repository / "tests/fixtures/behavioral/application/13_polyglot_code_map_contract"
        shutil.copyfile(mutation / variant / language / source.name, source)
        assert content != source.read_text()
        observed = self.application.generate_map(language, root, self.contract.binding_policy(binding))
        results = self.contract.evaluate_binding(self.application, LanguageId(language), observed, binding)
        assert any(subject in item.subject and not item.satisfied for item in results)
        source.write_text(content)
        recovered = self.application.generate_map(language, root, self.contract.binding_policy(binding))
        assert all(
            item.satisfied
            for item in self.contract.evaluate_binding(self.application, LanguageId(language), recovered, binding)
        )

    @pytest.mark.parametrize("language", ("python", "typescript", "php", "java", "ruby"))
    def test_tuple_enum_native_matrix_matches_independent_expectations(
        self, language: str, matrix_scan: Callable[[str, str, ScanPolicy], CodeMap]
    ) -> None:
        binding = next(
            binding
            for candidate, binding in self.contract.scenario_bindings()
            if candidate.value == language and binding.scenario == ScenarioId("tuple-enum")
        )
        observed = matrix_scan(
            language, str(self.contract.binding_root(binding)), self.contract.binding_policy(binding)
        )
        results = self.contract.evaluate_binding(self.application, LanguageId(language), observed, binding)
        assert results
        assert not [(item.subject, item.expected, item.actual) for item in results if not item.satisfied]
        expected = self.contract.matrix.catalog.expected[binding.scenario].root
        assert expected.kind is ScenarioKind.SOURCE_FACTS
        assert all(
            source.property_types and len(source.property_types) == len(source.attributes)
            for source in expected.sources.values()
        )
        for feature, supported in (
            ("fixed_tuples", {"python", "typescript"}),
            ("repeated_tuples", {"python", "typescript"}),
            ("enum_members", {"python", "typescript", "php", "java"}),
        ):
            applicability = expected.features[Identifier(feature)][LanguageId(language)]
            assert applicability.applicable == (language in supported)
            assert applicability.reason
            assert applicability.evidence == ((binding.scenario,) if language in supported else ())
