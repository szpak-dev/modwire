import json

import pytest

from modwire.application import CodeMap

from .base import StructuralPayloadCase


class TestRoundTrip(StructuralPayloadCase):
    @pytest.mark.parametrize("language", ("python", "typescript", "php", "java", "ruby"))
    def test_native_structural_payload_survives_public_map_and_manifest_round_trips(self, language: str) -> None:
        root = self.repository / "tests/fixtures/structural_fidelity"
        code_map = self.application.generate_map(language, str(root), self.scan_policy())
        assert code_map.extraction.files_found > 0
        assert CodeMap.model_validate_json(code_map.to_json()) == code_map
        format_ = self.application.implementation_manifest_formats()[0]
        document = self.application.implementation_manifest(code_map, format_)
        manifest = self.application.read_implementation_manifest(document)
        assert manifest.schema_version == 14
        assert len(manifest.callables) == sum(
            len(source.canonical_callables()) for source in code_map.extraction.files.values()
        )
        assert json.loads(document.payload) == manifest.model_dump(mode="json")
