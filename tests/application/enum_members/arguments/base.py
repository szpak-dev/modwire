from dataclasses import replace
from pathlib import Path

from modwire.application import (
    CodeMap,
    DeclarationIdentity,
    FileId,
    SourceDeclaration,
    SourceEnumMemberTypeForm,
    SourceTypeKind,
    SourceTypeNode,
    SourceTypeObservation,
)

from ...base_test import ApplicationTestCase


class EnumArgumentCase(ApplicationTestCase):
    def fixture_root(self, language: str) -> Path:
        return self.repository / "tests/fixtures/enum_type_arguments" / language

    def declaration(self, code_map: CodeMap, name: str) -> SourceDeclaration:
        return next(d for source in code_map.extraction.files.values() for d in source.declarations if d.name == name)

    def property_type(self, code_map: CodeMap, name: str) -> SourceTypeObservation:
        return next(p.type for p in self.declaration(code_map, "ExampleFields").properties if p.name == name)

    def member(self, code_map: CodeMap, owner: str, name: str) -> SourceEnumMemberTypeForm:
        declaration = self.declaration(code_map, owner)
        member = next(p for p in declaration.properties if p.name == name)
        return SourceEnumMemberTypeForm(
            kind=SourceTypeKind.ENUM_MEMBER,
            owner_declaration_id=declaration.declaration_id,
            member_declaration_id=member.declaration_id,
        )

    def with_target(self, python_map: CodeMap, slot: str, identity: DeclarationIdentity) -> CodeMap:
        file_id = FileId("example_consumer.py")
        consumer = python_map.extraction.files[file_id]
        observed = self.property_type(python_map, "example_single")
        member = self.member(python_map, "ExampleFirst", "EXAMPLE_END")
        reference = member.model_copy(update={"member_declaration_id": identity})
        result = SourceTypeObservation(
            root=observed.root.model_copy(update={"children": (SourceTypeNode(form=reference, children=()),)}),
            limitations=(),
        )
        if slot == "return_type":
            (function,) = consumer.functions
            changed = consumer.model_copy(update={"functions": (function.model_copy(update={"return_type": result}),)})
        else:
            (relation,) = consumer.declaration_relations
            form = result.root.form
            assert form.kind is SourceTypeKind.NAMED
            updated = replace(relation, target_type=result, target=form.target, target_reference=form.name)
            changed = consumer.model_copy(update={"declaration_relations": (updated,)})
        extraction = python_map.extraction.model_copy(
            update={"files": {**python_map.extraction.files, file_id: changed}}
        )
        return CodeMap.model_validate(python_map.model_copy(update={"extraction": extraction}))
