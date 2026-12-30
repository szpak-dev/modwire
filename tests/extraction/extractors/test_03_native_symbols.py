import re

from modwire.application import SourceDefaultKind, SourceScopeKind, SourceSignatureKind

from ...support.code_map_fixture.fixture_contract import PolyglotFixtureContract
from ..base_test import ExtractionTestCase

CALL_OCCURRENCE_FIXTURES = ExtractionTestCase.repository / "tests/fixtures/call_occurrences"
LANGUAGE_EXTENSIONS = ExtractionTestCase.repository / "tests/fixtures/code_map/language_extensions"


class TestNativeSymbols(ExtractionTestCase):
    contract = PolyglotFixtureContract(ExtractionTestCase.repository)

    def test_python_nullability_describes_the_property_value(self, native_language: str) -> None:
        if native_language != "python":
            mapped = self.application.generate_queryable_map(
                native_language, LANGUAGE_EXTENSIONS / native_language, self.scan_policy()
            )
            owner = next(
                item.item for item in mapped.classes().all() if item.item.name.split(".")[-1] == "ExampleImplementation"
            )
            selected = [
                item.is_optional for item in owner.properties if self.normalized_name(item.name) == "exampleoptional"
            ]
            assert selected == ([] if native_language == "ruby" else [native_language != "java"])
            return
        root = self.repository / "tests/fixtures/property_nullability"
        result = self.application.generate_queryable_map("python", str(root), self.scan_policy())
        declaration = result.classes().first()

        assert declaration is not None
        assert {member.name: member.is_optional for member in declaration.item.properties} == {
            "callback": False,
            "optional_callback": True,
            "nullable_elements": False,
            "optional_container": True,
            "optional_union": True,
            "annotated_required": False,
            "annotated_optional": True,
            "qualified_required": False,
            "qualified_optional": True,
            "default_none": True,
        }

    def normalized_name(self, value: str) -> str:
        return re.sub("[^a-z0-9]", "", value.casefold())

    def test_authored_identical_calls_keep_distinct_occurrence_identities(self) -> None:
        languages = self.application.discover(str(CALL_OCCURRENCE_FIXTURES), self.scan_policy())
        assert languages == self.application.supported_languages()

        for language in languages:
            root = CALL_OCCURRENCE_FIXTURES / language
            first = self.application.generate_queryable_map(language, str(root), self.scan_policy())
            second = self.application.generate_queryable_map(language, str(root), self.scan_policy())

            calls = tuple(
                item.item
                for item in first.calls().all()
                if self.normalized_name(item.item.source_callable_id.qualified_name).endswith("examplecaller")
            )
            assert tuple(item.ordinal for item in calls) == (1, 2)
            assert len({item.identity() for item in calls}) == 2
            assert len({item.source_callable_id.canonical() for item in calls}) == 1
            assert len({item.expression for item in calls}) == 1
            assert first.code_map.to_dict() == second.code_map.to_dict()

    def test_nested_and_constructor_calls_keep_lexical_occurrence_order(self) -> None:
        languages = self.application.discover(str(CALL_OCCURRENCE_FIXTURES), self.scan_policy())
        assert languages == self.application.supported_languages()

        for language in languages:
            root = CALL_OCCURRENCE_FIXTURES / language
            result = self.application.generate_queryable_map(language, str(root), self.scan_policy())
            calls = tuple(
                item.item
                for item in result.calls().all()
                if self.normalized_name(item.item.source_callable_id.qualified_name).endswith("examplemixedcaller")
            )

            assert tuple(item.ordinal for item in calls) == (1, 2, 3), language
            assert tuple(self.normalized_name(item.target_name) for item in calls) == (
                "exampleouter",
                "exampleinner",
                "examplevalue",
            ), language
            assert len({item.identity() for item in calls}) == 3, language

    def test_native_extractors_preserve_abstract_and_concrete_class_methods(self) -> None:
        for language in self.application.supported_languages():
            root = LANGUAGE_EXTENSIONS / language
            result = self.application.generate_queryable_map(language, str(root), self.scan_policy())
            abstract = result.abstract_classes().first()
            if abstract is not None:
                declaration = abstract.item
                assert tuple(self.normalized_name(item.name) for item in declaration.abstract_methods) == (
                    self.normalized_name("example_required"),
                ), language
                assert tuple(self.normalized_name(item.name) for item in declaration.methods) == (
                    self.normalized_name("example_concrete"),
                ), language
            else:
                concrete_abstract = (
                    result.classes()
                    .where_equal(lambda item: item.item.name.rsplit(".", 1)[-1], "ExampleAbstract")
                    .first()
                )
                assert concrete_abstract is not None
                declaration = concrete_abstract.item
                assert declaration.kind is declaration.kind.CLASS, language
                assert {self.normalized_name(item.name) for item in declaration.methods} >= {
                    self.normalized_name("example_required"),
                    self.normalized_name("example_concrete"),
                }, language
            concrete_result = (
                result.classes()
                .where_equal(lambda item: item.item.name.rsplit(".", 1)[-1], "ExampleImplementation")
                .first()
            )
            assert concrete_result is not None
            concrete = concrete_result.item
            assert self.normalized_name("example_required") in tuple(
                self.normalized_name(item.name) for item in concrete.methods
            ), language

    def test_nullable_class_members_remain_optional_when_the_extractor_publishes_optionality(self) -> None:
        optional_members: list[str] = []
        for language in self.application.supported_languages():
            root = LANGUAGE_EXTENSIONS / language
            result = self.application.generate_queryable_map(language, str(root), self.scan_policy())
            concrete_result = (
                result.classes()
                .where_equal(lambda item: item.item.name.rsplit(".", 1)[-1], "ExampleImplementation")
                .first()
            )
            assert concrete_result is not None
            concrete = concrete_result.item
            members = tuple(
                item
                for item in concrete.properties
                if self.normalized_name(item.name) == self.normalized_name("example_optional")
            )
            if not members:
                assert language == "ruby"
                continue
            assert len(members) == 1, language
            if members[0].is_optional:
                optional_members.append(language)

        assert set(optional_members) == {"python", "typescript", "php"}

    def test_interfaces_expose_method_signatures(self) -> None:
        interface_languages: list[str] = []
        for language in self.application.supported_languages():
            root = LANGUAGE_EXTENSIONS / language
            result = self.application.generate_queryable_map(language, str(root), self.scan_policy())
            interfaces = tuple(item.item for item in result.interfaces().all())
            if not interfaces:
                continue
            interface_languages.append(language)
            contracts = tuple(item for item in interfaces if item.name.rsplit(".", 1)[-1] == "ExampleContract")
            assert len(contracts) == 1, language
            assert self.normalized_name(contracts[0].abstract_methods[0].name) == self.normalized_name(
                "example_required"
            ), language
            assert len(contracts[0].abstract_methods[0].parameters) == 1, language

        assert set(interface_languages) == {"typescript", "php", "java"}

    def test_native_declaration_forms_use_shared_symbol_families(self, native_language: str) -> None:
        root = LANGUAGE_EXTENSIONS / native_language
        result = self.application.generate_queryable_map(native_language, root, self.scan_policy())
        declarations = {item.item.name: item.item.kind for item in result.declarations().all()}
        expected = {
            "python": {
                "ExampleAssignedValues": "class",
                "ExampleContract": "abstract_class",
                "ExampleImplementation": "class",
            },
            "typescript": {
                "ExampleContract": "interface",
                "ExampleCallback": "type_alias",
                "ExampleCallableObject": "type_alias",
                "ExampleAbstract": "abstract_class",
                "ExampleImplementation": "class",
            },
            "php": {
                "ExampleShapes.ExampleContract": "interface",
                "ExampleShapes.ExampleAbstract": "abstract_class",
                "ExampleShapes.ExampleImplementation": "class",
            },
            "ruby": {
                "ExampleLogging": "module",
                "ExampleValidation": "module",
                "ExampleClassMethods": "module",
                "ExampleAbstract": "class",
                "ExampleImplementation": "class",
                "ExampleSupport": "module",
            },
            "java": {
                "example.shapes.ExampleAbstract": "abstract_class",
                "example.shapes.ExampleAnnotation": "annotation",
                "example.shapes.ExampleContract": "interface",
                "example.shapes.ExampleImplementation": "class",
                "example.shapes.ExampleRecord": "record",
                "example.shapes.ExampleStatus": "enum",
            },
        }
        assert declarations == expected[native_language]

    def test_callable_object_keeps_optional_signature_arguments(self, native_language: str) -> None:
        root = LANGUAGE_EXTENSIONS / native_language
        result = self.application.generate_queryable_map(native_language, str(root), self.scan_policy())
        callback_result = result.types().where_equal(lambda item: item.item.name, "ExampleCallableObject").first()
        if native_language != "typescript":
            assert callback_result is None
            expected = {"module"} if native_language == "ruby" else set()
            assert {item.item.kind.value for item in result.types().all()} == expected
            return
        assert callback_result is not None
        callback = callback_result.item
        assert len(callback.signatures[0].parameters) == 2
        assert sum(parameter.is_optional for parameter in callback.signatures[0].parameters) == 1

    def test_python_async_arguments_and_top_level_callable_scope_are_preserved(self, native_language: str) -> None:
        if native_language != "python":
            root = self.repository / "tests/fixtures/code_map/parameter_kinds" / native_language
            result = self.application.generate_queryable_map(native_language, root, self.scan_policy())
            (item,) = [
                entry.item
                for entry in result.callables().all()
                if self.normalized_name(entry.item.name) == "exampleparameters"
            ]
            assert item.parameters
            assert item.placement.lexical_scope.kind is (
                SourceScopeKind.DECLARATION if native_language == "java" else SourceScopeKind.FILE
            )
            assert all(self.normalized_name(entry.item.name) != "exampleasync" for entry in result.callables().all())
            return
        root = LANGUAGE_EXTENSIONS / "python"
        result = self.application.generate_queryable_map("python", str(root), self.scan_policy())
        asynchronous_result = result.functions().where_equal(lambda item: item.item.name, "example_async").first()
        assert asynchronous_result is not None
        asynchronous = asynchronous_result.item
        assert len(asynchronous.parameters) == 2
        assert sum((parameter.default.kind is SourceDefaultKind.AUTHORED) for parameter in asynchronous.parameters) == 1
        names = {item.item.qualified_name for item in result.callables().all()}
        assert {"example_async", "example_outer"} <= names
        nested = (
            result.callables().where_equal(lambda item: item.item.qualified_name, "example_outer.example_inner").first()
        )
        assert nested is not None
        assert nested.item.placement.lexical_scope.kind is SourceScopeKind.DECLARATION
        assert nested.item.placement.lexical_scope.declaration_id.qualified_name == "example_outer"

    def test_function_alias_preserves_its_call_signature(self, native_language: str) -> None:
        root = LANGUAGE_EXTENSIONS / native_language
        result = self.application.generate_queryable_map(native_language, str(root), self.scan_policy())
        callback_result = result.types().where_equal(lambda item: item.item.name, "ExampleCallback").first()
        if native_language != "typescript":
            assert callback_result is None
            expected = {"module"} if native_language == "ruby" else set()
            assert {item.item.kind.value for item in result.types().all()} == expected
            return
        assert callback_result is not None
        callback = callback_result.item
        assert callback.visibility == "public"
        assert len(callback.signatures) == 1
        assert callback.signatures[0].kind is SourceSignatureKind.CALL
        assert len(callback.signatures[0].parameters) == 2
        assert sum(parameter.is_optional for parameter in callback.signatures[0].parameters) == 1

    def test_module_variable_shape_is_language_neutral(self) -> None:
        module_variable_languages: list[str] = []
        for language in self.application.supported_languages():
            root = LANGUAGE_EXTENSIONS / language
            result = self.application.generate_queryable_map(language, str(root), self.scan_policy())
            variables = tuple(
                item.item
                for item in result.values().all()
                if self.normalized_name(item.item.name) == self.normalized_name("example_variable")
            )
            if not variables:
                continue
            module_variable_languages.append(language)
            assert len(variables) == 1, language
            variable = variables[0]
            constant_result = result.values().where_equal(lambda item: item.item.name, "EXAMPLE_CONSTANT").first()
            assert constant_result is not None
            constant = constant_result.item
            assert variable.scope == constant.scope == "module", language
            assert variable.declaration_kind == "assignment", language
            assert constant.declaration_kind == "constant", language

        assert set(module_variable_languages) == {"python", "typescript", "php"}
