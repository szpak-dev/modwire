import hashlib
from pathlib import Path

from modwire.application import CodeMap, ModwireApplication, ScanPolicy

from ...support.code_map_fixture.fixture_contract import PolyglotFixtureContract
from ...support.code_map_fixture.matrix_report import ExtractionMatrixReport


class NativeFixtureMaps:
    """Reuse the current session's native report only for byte-identical fixture trees."""

    def __init__(
        self, application: ModwireApplication, contract: PolyglotFixtureContract, report: ExtractionMatrixReport
    ) -> None:
        self.application = application
        self.maps: dict[tuple[str, bytes], CodeMap] = {}
        for language, binding in contract.scenario_bindings():
            source = contract.binding_root(binding)
            observed = report.observations[language][binding.scenario]
            assert observed.language == language.value
            assert observed.extraction.manifest.policy == contract.binding_policy(binding)
            for entry in observed.extraction.manifest.sources:
                assert entry.content_digest == hashlib.sha256((source / entry.relative_path).read_bytes()).hexdigest()
            key = language.value, self.identity(source, observed.extraction.manifest.policy)
            self.maps[key] = observed

    def identity(self, root: Path, policy: ScanPolicy) -> bytes:
        identity = hashlib.sha256(policy.model_dump_json().encode())
        for path in sorted(root.rglob("*")):
            assert not path.is_symlink()
            identity.update(path.relative_to(root).as_posix().encode() + b"\0")
            if path.is_file():
                identity.update(b"F" + hashlib.sha256(path.read_bytes()).digest())
            else:
                identity.update(b"D")
        return identity.digest()

    def capture(self, language: str, root: str, policy: ScanPolicy) -> CodeMap:
        key = language, self.identity(Path(root), policy)
        if key in self.maps:
            return self.maps[key]
        return self.application.generate_map(language, root, policy)
