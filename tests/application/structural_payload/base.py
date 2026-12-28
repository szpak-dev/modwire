from modwire.application import SourceFile

from ..base_test import ApplicationTestCase


class StructuralPayloadCase(ApplicationTestCase):
    def unresolved(self, name: str, reason: str) -> dict[str, object]:
        return {"kind": "named", "name": name, "target": {"kind": "unresolved", "reason": reason}}

    def structural_source(self, language: str, relative_path: str) -> SourceFile:
        root = self.repository / "tests/fixtures/structural_fidelity"
        code_map = self.application.generate_map(language, str(root), self.scan_policy())
        return code_map.extraction.files[relative_path]
