from .base_test import ApplicationTestCase


class TestParameterAndVisibilityBehavior(ApplicationTestCase):
    def test_method_keeps_authored_defaults_and_required_arguments_around_varargs(self, native_language: str) -> None:
        root = (
            self.repository / "tests/fixtures/behavioral/parameter_and_visibility/required_parameters" / native_language
        )
        result = self.application.generate_map(native_language, root, self.scan_policy())
        (source,) = result.extraction.files.values()
        (method,) = source.canonical_callables()
        absent = {"kind": "absent"}
        if native_language in ("python", "ruby"):
            second_kind = "positional_only" if native_language == "ruby" else "positional_or_named"
            expected = (
                ("example_first", "positional_only", False, absent),
                ("example_second", second_kind, True, {"kind": "authored", "expression": "2"}),
                ("example_args", "variadic_positional", True, absent),
                ("example_required", "named_only", False, absent),
                ("example_named", "named_only", True, {"kind": "authored", "expression": '"example"'}),
                ("example_kwargs", "variadic_named", True, absent),
            )
        elif native_language == "java":
            expected = (
                ("exampleFirst", "positional_only", False, absent),
                ("exampleRequired", "positional_only", False, absent),
                ("exampleRest", "variadic_positional", True, absent),
            )
        else:
            passing = "positional_or_named" if native_language == "php" else "positional_only"
            expected = (
                ("exampleDefault", passing, False, {"kind": "authored", "expression": '""'}),
                ("exampleRequired", passing, False, absent),
                ("exampleRest", "variadic_positional", True, absent),
            )
        assert (
            tuple(
                (item.binding.name, item.kind.value, item.is_optional, item.default.model_dump(mode="json"))
                for item in method.parameters
            )
            == expected
        )

    def test_ruby_attribute_visibility_keeps_all_origins_and_instance_assignments(self, native_language: str) -> None:
        if native_language != "ruby":
            root = self.repository / "tests/fixtures/code_map/computed_properties" / native_language
            (source,) = self.application.generate_map(
                native_language, root, self.scan_policy()
            ).extraction.files.values()
            owner = next(item for item in source.declarations if item.name == "ExampleProperties")
            value = next(item for item in owner.properties if item.name == "example_value")
            assert value.origins
            assert all(origin.kind.value != "attribute_declaration" for origin in value.origins)
            assert value.visibility.value == "public"
            assert not any(item.name.startswith("@") for item in owner.properties)
            return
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
