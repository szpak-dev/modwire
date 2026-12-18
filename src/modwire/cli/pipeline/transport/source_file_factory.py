from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass

from wireup import injectable

from ....extraction.extractors.models.parsed_source_file import ParsedSourceFile
from ....shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ....shared.code.models.source_types.enum_member_form import SourceEnumMemberTypeForm
from ....shared.code.models.source_types.imported_member_form import SourceImportedMemberTypeForm
from ....shared.code.models.sources.file_id import FileId
from ....shared.code.models.sources.import_identity import ImportIdentity
from ....shared.code.models.sources.source_file import SourceFile


@injectable
@dataclass(frozen=True)
class SourceFileFactory:
    @contextmanager
    def collect_enum_member_references(
        self,
    ) -> Generator[set[tuple[DeclarationIdentity, DeclarationIdentity]], None, None]:
        references: set[tuple[DeclarationIdentity, DeclarationIdentity]] = set()
        token = SourceEnumMemberTypeForm.decoding_references.set(references)
        imported = SourceImportedMemberTypeForm.decoded_in_file.set(False)
        try:
            yield references
        finally:
            SourceImportedMemberTypeForm.decoded_in_file.reset(imported)
            SourceEnumMemberTypeForm.decoding_references.reset(token)

    def create(
        self,
        file_id: FileId,
        import_identity: ImportIdentity,
        parsed: ParsedSourceFile,
        references: set[tuple[DeclarationIdentity, DeclarationIdentity]],
    ) -> SourceFile:
        source = SourceFile.model_construct(
            file_id=file_id,
            import_identity=import_identity,
            imports=parsed.imports,
            exports=parsed.exports,
            namespaces=tuple(parsed.namespaces),
            declarations=tuple(parsed.declarations),
            functions=tuple(parsed.functions),
            values=tuple(parsed.values),
            callable_values=tuple(parsed.callable_values),
            anonymous_callables=tuple(parsed.anonymous_callables),
            calls=tuple(parsed.calls),
            declaration_relations=tuple(parsed.declaration_relations),
            callable_aliases=tuple(parsed.callable_aliases),
            member_relations=tuple(parsed.member_relations),
            inventory=parsed.inventory,
            unresolved_methods=tuple(parsed.unresolved_methods),
            line_count=parsed.line_count,
            code_line_count=parsed.code_line_count,
            public_symbol_count=parsed.public_symbol_count,
        ).validate_facts()
        object.__setattr__(source, "enum_member_reference_candidates", frozenset(references))
        if SourceImportedMemberTypeForm.decoded_in_file.get(None) is False:
            object.__setattr__(source, "imported_members", frozenset[SourceImportedMemberTypeForm]())
        return source
