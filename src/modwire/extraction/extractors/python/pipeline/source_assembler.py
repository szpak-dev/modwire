from dataclasses import dataclass

from wireup import injectable

from .....shared.code.models.inventories.file_inventory_coverage import FileInventoryCoverage
from ...models.parsed_source_file import ParsedSourceFile
from ..semantics.catalog import PythonSemanticCatalog


@injectable
@dataclass(frozen=True)
class PythonSourceAssembler:
    def assemble(self, catalog: PythonSemanticCatalog, inventory: FileInventoryCoverage) -> ParsedSourceFile:
        return ParsedSourceFile(
            inventory=inventory,
            unresolved_methods=[],
            callable_aliases=[],
            member_relations=list(catalog.member_relations),
            imports=list(catalog.imports),
            exports=list(catalog.exports),
            namespaces=list(catalog.namespaces),
            declarations=list(catalog.declarations),
            functions=list(catalog.functions),
            values=list(catalog.values),
            callable_values=list(catalog.callable_values),
            anonymous_callables=list(catalog.anonymous_callables),
            calls=list(catalog.calls),
            declaration_relations=list(catalog.declaration_relations),
            line_count=catalog.line_count,
            code_line_count=catalog.code_line_count,
            public_symbol_count=catalog.public_symbol_count,
        )
