from modwire.application import (
    CodeMap,
    FileId,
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
