from modwire.application import (
    CodeMap,
    SourceClassProperty,
)

from ..base_test import ApplicationTestCase


class TupleEnumCase(ApplicationTestCase):
    def example_map(self, language: str) -> CodeMap:
        return self.application.generate_map(
            language, self.repository / "tests/fixtures/tuple_enum" / language, self.scan_policy()
        )

    def example_properties(self, code_map: CodeMap, owner: str) -> tuple[SourceClassProperty, ...]:
        return next(
            declaration.properties
            for source in code_map.extraction.files.values()
            for declaration in source.declarations
            if declaration.declaration_id.qualified_name.split(".")[-1] == owner
        )
