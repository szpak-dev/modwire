import pytest

from modwire.application import SourceDefaultKind

from .base_test import ApplicationTestCase


class TestParameterAndVisibilityBehavior(ApplicationTestCase):
    @pytest.mark.parametrize("language", ("typescript", "php"))
    def test_default_before_required_parameter_preserves_default_without_allowing_omission(self, language: str) -> None:
        root = self.repository / "tests/fixtures/behavioral/parameter_and_visibility/required_parameters" / language

        result = self.application.generate_map(language, str(root), self.scan_policy())

        source = next(iter(result.extraction.files.values()))
        parameters = source.functions[0].parameters
        assert tuple(parameter.is_optional for parameter in parameters) == (False, False, True)
        assert parameters[0].default.kind is SourceDefaultKind.AUTHORED
        assert parameters[0].default.expression == '""'
        assert parameters[1].default.kind is SourceDefaultKind.ABSENT
        assert parameters[2].default.kind is SourceDefaultKind.ABSENT

    def test_ruby_attribute_visibility_keeps_all_origins_and_instance_assignments(self) -> None:
        root = self.repository / "tests/fixtures/behavioral/parameter_and_visibility/attribute_visibility"

        result = self.application.generate_map("ruby", str(root), self.scan_policy())

        properties = {item.name: item for item in result.extraction.files["example.rb"].declarations[0].properties}
        assert {
            name: (properties[name].visibility.value, properties[name].visibility_origin.value)
            for name in ("example_default", "example_private", "example_protected", "example_repeated")
        } == {
            "example_default": ("public", "language_default"),
            "example_private": ("private", "explicit"),
            "example_protected": ("protected", "explicit"),
            "example_repeated": ("public", "explicit"),
        }
        assert len(properties["example_repeated"].origins) == 2
        assert {origin.kind.value for origin in properties["example_repeated"].origins} == {"attribute_declaration"}
        assigned = properties["@example_private"]
        assert len(assigned.origins) == 2
        assert tuple(value.expression for value in assigned.assigned_values) == ("1", "2")
