import pytest

from modwire.application import SourceFile

from ..base_test import ApplicationTestCase


class StructuralPayloadCase(ApplicationTestCase):
    def unresolved(self, name: str, reason: str) -> dict[str, object]:
        return {"kind": "named", "name": name, "target": {"kind": "unresolved", "reason": reason}}

    def structural_source(self, language: str, relative_path: str) -> SourceFile:
        root = self.repository / "tests/fixtures/structural_fidelity"
        code_map = self.application.generate_map(language, str(root), self.scan_policy())
        return code_map.extraction.files[relative_path]

    @pytest.fixture(scope="module")
    def native_structure(self, native_language: str) -> SourceFile:
        name = {
            "python": "example.py",
            "typescript": "example.ts",
            "java": "Example.java",
            "php": "Example.php",
            "ruby": "example.rb",
        }[native_language]
        return self.structural_source(native_language, f"{native_language}/src/{name}")

    def assert_owner(self, source: SourceFile, language: str) -> None:
        owner = next(item for item in source.declarations if item.name.split(".")[-1] == "ExampleOwner")
        other = next(item for item in source.declarations if item.name.split(".")[-1] == "ExampleOther")
        method_name = "example_method" if language in ("python", "ruby") else "exampleMethod"
        methods = [method for method in owner.methods if method.name == method_name]
        assert methods
        assert all(method.owner_declaration_id == owner.declaration_id for method in methods)
        assert any(
            method.name == method_name and method.owner_declaration_id == other.declaration_id
            for method in other.methods
        )
        assert bool(source.callable_aliases) == (language == "ruby")
        assert any(item.signatures for item in source.declarations) == (language == "typescript")
        assert any(item.kind.value == "record" for item in source.declarations) == (language == "java")
