from shutil import copyfile

import pytest

from modwire.application import (
    CacheStage,
    CodeMap,
    FileId,
    ModwireApplication,
    ScanPolicy,
    SourceBindingKind,
    SourceParseError,
    SourceResolvedTarget,
    SourceTypeKind,
    SourceTypeNode,
)

from ...support.native_source import NativeSource
from .base import TypeEvidenceCase
from .examples import ExampleMaps


class TestTypeEvidenceCache(TypeEvidenceCase):
    def aliases(self, code_map: CodeMap) -> tuple[SourceTypeNode, ...]:
        source = code_map.extraction.files[FileId("example_consumer.py")]
        function = next(item for item in source.functions if item.name == "example_types")
        callback = function.parameters[0].type.root
        pair = function.parameters[-1].type.root
        return callback.children[0], callback.children[-1], *pair.children, function.return_type.root.children[0]

    def test_excluded_provider_cannot_survive_as_a_cached_target(
        self, native_source: NativeSource, examples: ExampleMaps
    ) -> None:
        language = native_source.language
        if language != "python":
            root = self.project(
                {
                    "src/commerce/payments/" + name: content
                    for name, content in self.fixture_files(
                        f"code_map/reference_shop/languages/{language}/src/commerce/payments"
                    ).items()
                }
            )
            (provider,) = (root / "src/commerce/payments/domain/model").glob(f"*{native_source.suffix}")
            relative = provider.relative_to(root).as_posix()
            cache = self.cache_options("example-provider")
            full = self.application.generate_map_cached(language, root, ScanPolicy(), cache)
            self.assert_payment(full, relative, True)
            policy = ScanPolicy(excluded_patterns=(relative,))
            limited = ModwireApplication.create().generate_map_cached(language, root, policy, cache)
            assert limited == self.application.generate_map(language, root, policy)
            assert relative not in limited.extraction.files
            self.assert_payment(limited, relative, False)
            recovered = ModwireApplication.create().generate_map_cached(language, root, ScanPolicy(), cache)
            self.assert_payment(recovered, relative, True)
            assert recovered == full
            return
        root = str(examples.root("python"))
        cache = self.cache_options("example-excluded")
        full = self.application.generate_map_cached("python", root, ScanPolicy(), cache)
        policy = ScanPolicy(excluded_patterns=("example_provider.py",))
        limited = ModwireApplication.create().generate_map_cached("python", root, policy, cache)
        assert limited == self.application.generate_map("python", root, policy)
        for node in self.aliases(limited):
            assert node.form.kind is SourceTypeKind.NAMED and node.form.name == "ExampleAlias"
            assert node.form.target.kind is SourceBindingKind.UNRESOLVED
        assert self.application.generate_map_cached("python", root, ScanPolicy(), cache) == full

    def test_provider_failure_then_edit_rebinds_every_unchanged_consumer_occurrence(
        self, native_source: NativeSource
    ) -> None:
        language = native_source.language
        if language != "python":
            root = self.project(
                {
                    "src/commerce/payments/" + name: content
                    for name, content in self.fixture_files(
                        f"code_map/reference_shop/languages/{language}/src/commerce/payments"
                    ).items()
                }
            )
            (provider,) = (root / "src/commerce/payments/domain/model").glob(f"*{native_source.suffix}")
            relative = provider.relative_to(root).as_posix()
            cache = self.cache_options("example-provider")
            full = self.application.generate_map_cached(language, root, ScanPolicy(), cache)
            self.assert_payment(full, relative, True)
            content = provider.read_bytes()
            copyfile(native_source.invalid, provider)
            with pytest.raises(SourceParseError) as error:
                self.application.generate_map_cached(language, root, ScanPolicy(), cache)
            assert error.value.path == str(provider)
            provider.write_bytes(content + b"\n")
            changed = ModwireApplication.create().generate_map_cached(language, root, ScanPolicy(), cache)
            self.assert_payment(changed, relative, True)
            assert changed == self.application.generate_map(language, root, ScanPolicy())
            assert (
                changed.extraction.files[relative].declarations[0].declaration_id.content_digest
                != full.extraction.files[relative].declarations[0].declaration_id.content_digest
            )
            return
        root = self.project(self.fixture_files("type_evidence/python"))
        provider = root / "example_provider.py"
        cache = self.cache_options("example-edited")
        original = self.application.generate_map_cached("python", str(root), ScanPolicy(), cache)
        fixtures = self.repository / "tests/fixtures"
        copyfile(fixtures / "behavioral/application/22_imported_enum_members/providers/broken.py", provider)
        with pytest.raises(SourceParseError) as error:
            self.application.generate_map_cached("python", str(root), ScanPolicy(), cache)
        assert error.value.path == str(provider)
        copyfile(fixtures / "type_evidence/edits/example_provider.py", provider)
        edited = ModwireApplication.create().generate_map_cached("python", str(root), ScanPolicy(), cache)
        assert edited == self.application.generate_map("python", str(root), ScanPolicy())
        target = edited.extraction.files[FileId(provider.name)].declarations[0].declaration_id
        previous = original.extraction.files[FileId(provider.name)].declarations[0].declaration_id
        assert previous.content_digest != target.content_digest
        for node in self.aliases(edited):
            assert node.form.kind is SourceTypeKind.NAMED
            assert node.form.target == SourceResolvedTarget(declaration_id=target)

    @pytest.mark.parametrize("language", ("python", "typescript", "java", "php", "ruby"))
    def test_reopened_hit_and_json_roundtrip_preserve_all_type_evidence(
        self, examples: ExampleMaps, language: str
    ) -> None:
        root = str(examples.root(language))
        cache = self.cache_options("example-types")
        cold = self.application.generate_map_cached(language, root, ScanPolicy(), cache)
        warm = ModwireApplication.create().generate_map_cached_with_diagnostics(language, root, ScanPolicy(), cache)
        assert warm.outcome(CacheStage.CODE_MAP).hits == 1
        assert warm.value.producer.extractor.model_dump_json() == cold.producer.extractor.model_dump_json()
        assert CodeMap.model_validate_json(warm.value.to_json()) == cold == examples.scan(language)

    def assert_payment(self, observed: CodeMap, provider: str, selected: bool) -> None:
        (consumer,) = (source for path, source in observed.extraction.files.items() if "/actions/" in path)
        (method,) = consumer.declarations[0].methods
        assert method.name == "capture"
        (parameter,) = method.parameters
        form = parameter.type.root.form
        (edge,) = observed.dependency_graph.edges
        (dependency,) = consumer.imports
        assert edge.from_id == consumer.file_id
        assert edge.to_id == dependency.target_file_id == (provider if selected else None)
        relative = observed.language in ("ruby", "typescript")
        assert (
            edge.resolution.value
            == dependency.resolution.value
            == ("resolved" if selected else "unresolved" if relative else "external")
        )
        if relative:
            assert edge.specifier == dependency.path == "../../domain/model/payment"
        if observed.language == "ruby":
            assert form.kind is SourceTypeKind.ABSENT
            return
        assert form.kind is SourceTypeKind.NAMED and form.name == "Payment"
        if selected:
            (owner,) = observed.extraction.files[FileId(provider)].declarations
            assert form.target == SourceResolvedTarget(declaration_id=owner.declaration_id)
        else:
            assert form.target.kind is SourceBindingKind.UNRESOLVED
