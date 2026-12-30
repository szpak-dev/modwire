import shutil
from functools import cached_property

import pytest

from modwire.application import (
    CodeMap,
    InventoryStatus,
    ModwireApplication,
    ScanPolicy,
    SourceDeclaration,
    SourceMemberRelationKind,
)

from ...support.code_map_fixture.fixture_contract import PolyglotFixtureContract
from ...support.code_map_fixture.language_capability_matrix.oracle.binding import LanguageScenarioBinding
from ...support.code_map_fixture.language_capability_matrix.values.names.scenario_id import ScenarioId
from ..base_test import ApplicationTestCase


class ComputedPropertyCase(ApplicationTestCase):
    @cached_property
    def contract(self) -> PolyglotFixtureContract:
        return PolyglotFixtureContract(self.repository)

    def binding(self, language: str) -> LanguageScenarioBinding:
        return next(
            binding
            for candidate, binding in self.contract.scenario_bindings()
            if candidate.value == language and binding.scenario == ScenarioId("computed-properties")
        )

    def example_map(self, language: str) -> CodeMap:
        return self.application.generate_map(
            language,
            str(self.repository / "tests/fixtures/code_map/computed_properties" / language),
            self.scan_policy(),
        )

    def owner(self, code_map: CodeMap, name: str) -> SourceDeclaration:
        return next(
            declaration
            for source in code_map.extraction.files.values()
            for declaration in source.declarations
            if declaration.name == name
        )

    def copy_python_scenario(self, scenario: str) -> None:
        shutil.copyfile(
            self.repository / "tests/fixtures/computed_properties/python" / scenario,
            self.workspace / "example.py",
        )

    @pytest.fixture(scope="package")
    def python_scenarios(self) -> CodeMap:
        root = ApplicationTestCase.repository / "tests/fixtures/computed_properties/python"
        result = ModwireApplication.create().generate_map("python", root, ScanPolicy())
        assert CodeMap.model_validate_json(result.to_json()) == result
        return result

    @pytest.fixture(scope="package")
    def property_map(self) -> CodeMap:
        root = ApplicationTestCase.repository / "tests/fixtures/code_map/computed_properties/python"
        return ModwireApplication.create().generate_map("python", root, ScanPolicy())

    @pytest.fixture(scope="module")
    def native_properties(self, native_language: str) -> CodeMap:
        return self.example_map(native_language)

    def assert_native_accessors(self, result: CodeMap) -> None:
        language = result.producer.extractor.language
        (source,) = result.extraction.files.values()
        owner = self.owner(result, "ExampleProperties")
        ordinary = self.owner(result, "ExampleOrdinary")
        assert [method.name for method in ordinary.methods] == ["get_example"]
        assert ordinary.properties == ()
        assert owner.inventory.properties.status is InventoryStatus.COMPLETE
        assert {prop.name for prop in owner.properties} == {
            "java": {"example_value"},
            "php": {"example_value", "example_sibling"},
            "ruby": {"example_value", "example_read", "example_write"},
            "typescript": {"example_value", "example_sibling"},
        }[language]
        if language == "typescript":
            (value,) = [p for p in owner.properties if p.name == "example_value"]
            assert {item.kind for item in source.member_relations} == {
                SourceMemberRelationKind.GETTER_OF,
                SourceMemberRelationKind.SETTER_OF,
            }
            assert all(item.target.declaration_id == value.declaration_id for item in source.member_relations)
        else:
            assert source.member_relations == ()
            expected = InventoryStatus.INCOMPLETE if language == "php" else InventoryStatus.COMPLETE
            assert source.inventory.member_relations.status is expected
