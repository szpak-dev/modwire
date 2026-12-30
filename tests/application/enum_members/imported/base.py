import pytest

from modwire.application import (
    CapabilityStatus,
    CodeMap,
    FileId,
    SourceDependencyResolution,
    SourceEnumMemberTypeForm,
    SourceTypeKind,
    SourceTypeObservation,
)

from ...base_test import ApplicationTestCase

FIXTURES = "behavioral/application/22_imported_enum_members"


class ImportedMemberCase(ApplicationTestCase):
    def source(self, name: str) -> str:
        return self.fixture_source(f"{FIXTURES}/{name}.py")

    def scan(self, files: dict[str, str]) -> CodeMap:
        return self.application.generate_map("python", self.project(files), self.scan_policy())

    def observed(self, result: CodeMap) -> SourceTypeObservation:
        source = result.extraction.files[FileId("example_consumer.py")]
        owner = next(item for item in source.declarations if item.name == "ExampleFields")
        (field,) = owner.properties
        return field.type

    def member(self, result: CodeMap, path: str, name: str) -> SourceEnumMemberTypeForm:
        source = result.extraction.files[FileId(path)]
        owner = next(item for item in source.declarations if item.name == "ExampleMode")
        member = next(item for item in owner.properties if item.name == name)
        return SourceEnumMemberTypeForm(
            kind=SourceTypeKind.ENUM_MEMBER,
            owner_declaration_id=owner.declaration_id,
            member_declaration_id=member.declaration_id,
        )

    @pytest.fixture(scope="module")
    def imported_control(self, native_language: str) -> CodeMap:
        if native_language == "python":
            root = self.repository / "tests/fixtures/behavioral/application/22_imported_enum_members/external"
            return self.application.generate_map(native_language, root, self.scan_policy())
        root = self.repository / "tests/fixtures/implementation_manifest" / native_language / "dependencies"
        return self.application.generate_map(native_language, root, self.scan_policy())

    def assert_no_imported_evidence(self, result: CodeMap) -> None:
        assert result.producer.extractor.type_forms[SourceTypeKind.IMPORTED_MEMBER] is CapabilityStatus.UNSUPPORTED
        (source,) = result.extraction.files.values()
        assert source.imports
        assert all(item.resolution is SourceDependencyResolution.EXTERNAL for item in source.imports)
        assert all(item.target_file_id is None for item in source.imports)
        assert source.canonical_callables()
        for item in source.canonical_callables():
            for slot in (item.return_type, *(parameter.type for parameter in item.parameters)):
                assert SourceTypeKind.IMPORTED_MEMBER not in result.type_kinds(slot)
        assert CodeMap.model_validate_json(result.to_json()) == result
