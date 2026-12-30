import shutil
from copy import copy, deepcopy
from dataclasses import replace

import pytest
from pydantic import TypeAdapter, ValidationError

from modwire.application import (
    CodeMap,
    CodeValidationError,
    CodeViolation,
    DeclarationFamily,
    DeclarationIdentity,
    FileId,
    SourceDeclarationScope,
    SourceFile,
    SourceManifest,
    SourceParameter,
    SourceParameterKind,
    SourceParseError,
    SourcePlacement,
    SourceScopeKind,
    SourceTypeObservation,
)

from ..support.native_source import NativeSource
from .base_test import ApplicationTestCase


class TestCodeMapReuse(ApplicationTestCase):
    @pytest.fixture(scope="module")
    def call_source(self, native_language: str) -> SourceFile:
        language = native_language
        root = self.repository / "tests/fixtures/implementation_manifest" / language / "calls"
        (source,) = self.application.generate_map(language, root, self.scan_policy()).extraction.files.values()
        assert len(source.calls) == 2
        assert len(source.canonical_callables()) == 2
        return source

    @pytest.fixture(scope="module")
    def reusable_map(self, native_language: str) -> CodeMap:
        root = self.repository / "tests/fixtures/code_map_reuse/identities" / native_language
        return self.application.generate_map(native_language, root, self.scan_policy())

    @pytest.fixture
    def reusable_source(self, reusable_map: CodeMap) -> SourceFile:
        first, second = reusable_map.extraction.files.values()
        assert first.file_id != second.file_id
        assert len(first.canonical_callables()) == 2
        return first

    @pytest.mark.parametrize(
        "order",
        (
            ((0, 1), (0, 3), (0, 8)),
            ((0, 3), (0, 1), (0, 2)),
            ((0, 2), (1, 3), (0, 1), (1, 1)),
        ),
    )
    def test_call_ordinals_allow_gaps_reordering_and_interleaved_owners(
        self, call_source: SourceFile, order: tuple[tuple[int, int], ...]
    ) -> None:
        source = call_source
        callables = source.canonical_callables()
        calls = tuple(
            replace(source.calls[0], source_callable_id=callables[owner].declaration_id, ordinal=ordinal)
            for owner, ordinal in order
        )
        changed = source.model_copy(update={"calls": calls})

        assert changed.validate_facts().calls == calls
        assert SourceFile.model_validate_json(changed.to_json()).calls == calls

    @pytest.mark.parametrize(
        "order",
        (
            ((0, 1), (0, 1)),
            ((0, 1), (1, 1), (0, 1)),
            ((0, 3), (0, 2), (0, 3)),
            ((0, 2), (1, 1), (0, 1), (1, 1)),
        ),
    )
    def test_call_ordinal_duplicates_are_rejected_for_reordered_and_interleaved_owners(
        self, call_source: SourceFile, order: tuple[tuple[int, int], ...]
    ) -> None:
        source = call_source
        callables = source.canonical_callables()
        calls = tuple(
            replace(source.calls[0], source_callable_id=callables[owner].declaration_id, ordinal=ordinal)
            for owner, ordinal in order
        )
        changed = source.model_copy(update={"calls": calls})

        with pytest.raises(CodeValidationError) as assembled:
            changed.validate_facts()
        with pytest.raises(CodeValidationError) as external:
            SourceFile.model_validate_json(changed.to_json())

        assert assembled.value.violation is CodeViolation.DUPLICATE_CALL
        assert external.value.violation is CodeViolation.DUPLICATE_CALL

    def test_native_batch_parse_failure_preserves_diagnostics_and_recovers(self, native_source: NativeSource) -> None:
        language = native_source.language
        root = self.workspace / language
        shutil.copytree(self.repository / f"tests/fixtures/implementation_manifest/{language}/canonical/src", root)
        (original,) = root.glob(f"*{native_source.suffix}")
        broken = native_source.invalid
        target = root / native_source.path("example_broken")
        shutil.copyfile(broken, target)

        with pytest.raises(SourceParseError) as raised:
            self.application.generate_map(language, str(root), self.scan_policy())

        assert raised.value.language == language
        assert raised.value.line >= 1
        assert raised.value.column >= 1
        target.unlink()
        recovered = self.application.generate_map(language, str(root), self.scan_policy())
        assert tuple(recovered.extraction.files) == (original.name,)

    @pytest.mark.parametrize("line_ending", (b"\n", b"\r\n", b"\r"))
    def test_native_locations_after_multibyte_text(self, native_source: NativeSource, line_ending: bytes) -> None:
        if native_source.language != "java":
            fixture = (
                self.repository
                / "tests/fixtures/code_map_reuse/locations"
                / native_source.language
                / native_source.path("example")
            )
            content = fixture.read_bytes().replace(b"\n", line_ending)
            (self.workspace / fixture.name).write_bytes(content)
            result = self.application.generate_map(native_source.language, self.workspace, self.scan_policy())
            (source,) = result.extraction.files.values()
            if native_source.language == "ruby" and line_ending == b"\r":
                assert not source.declarations
                assert not source.canonical_callables()
                return
            (owner,) = source.declarations
            assert owner.name == "ExampleValue"
            (method,) = owner.methods
            assert method.name == "example_method"
            assert 4 == method.line_start <= method.line_end <= source.line_count
            assert CodeMap.model_validate_json(result.to_json()) == result
            return
        fixture = self.repository / "tests/fixtures/code_map_reuse/java/Example.java"
        root = self.workspace / "example-java"
        root.mkdir()
        content = fixture.read_bytes().replace(b"\n", line_ending)
        (root / "Example.java").write_bytes(content)

        source = self.application.generate_map("java", str(root), self.scan_policy()).extraction.files[
            FileId("Example.java")
        ]
        value = next(item for item in source.values if item.name == "exampleValue")
        scope = value.placement.lexical_scope
        assert scope.kind is SourceScopeKind.BLOCK
        expected_start = content.index(b"{", content.index(b"if"))
        assert scope.start_utf8_offset == expected_start
        assert scope.end_utf8_offset == content.index(b"}", expected_start) + 1

    @pytest.mark.parametrize("reference", (-1, 0, True, 0.5))
    def test_public_documents_reject_internal_value_references(self, reference: object) -> None:
        payload = {
            "binding": {"kind": "named", "name": "example"},
            "type": reference,
            "kind": SourceParameterKind.POSITIONAL_ONLY,
            "default": {"kind": "absent"},
            "is_optional": False,
            "is_by_reference": False,
        }
        with pytest.raises(ValidationError) as failure:
            SourceParameter.model_validate(payload)
        assert all(error["loc"][0] == "type" for error in failure.value.errors())
        payload["type"] = {"root": {"form": {"kind": "absent"}, "children": []}, "limitations": []}
        assert SourceParameter.model_validate(payload).model_dump(mode="json") == payload

    def test_type_slot_requires_explicit_absence_and_recovers_after_missing_state(self) -> None:
        with pytest.raises(ValidationError):
            SourceTypeObservation.model_validate({})
        value = {"root": {"form": {"kind": "absent"}, "children": []}, "limitations": []}
        assert SourceTypeObservation.model_validate(value).model_dump(mode="json") == value

    @pytest.mark.parametrize("line_ending", (b"\n", b"\r\n", b"\r"))
    def test_preserves_line_counts_for_each_line_ending(self, native_source: NativeSource, line_ending: bytes) -> None:
        if native_source.language != "ruby":
            name = native_source.path("example")
            fixture = self.repository / "tests/fixtures/code_map_reuse/locations" / native_source.language / name
            (self.workspace / name).write_bytes(fixture.read_bytes().replace(b"\n", line_ending))
            result = self.application.generate_map(native_source.language, self.workspace, self.scan_policy())
            (source,) = result.extraction.files.values()
            physical = len(fixture.read_bytes().splitlines())
            (entry,) = self.application.observe_sources(
                native_source.language, str(self.workspace), self.scan_policy()
            ).entries
            assert entry.line_count == physical
            trailing = 0 if native_source.language == "python" else 1
            assert source.line_count == physical + trailing
            assert all(
                1 <= item.line_start <= item.line_end <= source.line_count for item in source.canonical_callables()
            )
            return
        fixture = self.repository / "tests/fixtures/code_map_reuse/ruby_lines/example.rb"
        root = self.workspace / "example-ruby"
        root.mkdir()
        (root / "example.rb").write_bytes(fixture.read_bytes().replace(b"\n", line_ending))

        source = self.application.generate_map("ruby", str(root), self.scan_policy()).extraction.files[
            FileId("example.rb")
        ]

        assert source.line_count == 4
        assert source.code_line_count == 0

    def test_ruby_keeps_imports_and_calls_in_their_authored_scopes(self, native_language: str) -> None:
        if native_language != "ruby":
            root = self.repository / "tests/fixtures/implementation_manifest" / native_language / "dependencies"
            (source,) = self.application.generate_map(
                native_language, root, self.scan_policy()
            ).extraction.files.values()
            (owner,) = source.canonical_callables()
            assert source.imports and source.calls
            assert all(call.source_callable_id == owner.declaration_id for call in source.calls)
            assert all(item.resolution == "external" for item in source.imports)
            return
        root = self.repository / "tests/fixtures/code_map_reuse/ruby"
        source = self.application.generate_map("ruby", str(root), self.scan_policy()).extraction.files[
            FileId("example.rb")
        ]

        assert [item.path for item in source.imports] == [
            "example/root",
            "example/default",
            "example/local",
            "example/lambda-default",
        ]
        assert [
            item.target_name
            for item in source.calls
            if item.source_callable_id.qualified_name == "Example.Owner.example_outer"
        ] == ["require_relative", "example_call", "each", "example_items"]
        assert [
            item.target_name
            for item in source.calls
            if item.source_callable_id.qualified_name == "Example.Owner.example_outer.example_proc"
        ] == ["example_lambda_call"]
        assert [
            item.target_name
            for item in source.calls
            if item.source_callable_id.qualified_name == "Example.Owner.example_inner"
        ] == ["example_inner_call"]
        anonymous = source.anonymous_callables[0]
        assert [item.target_name for item in source.calls if item.source_callable_id == anonymous.declaration_id] == [
            "example_block_call"
        ]
        owner = next(item for item in source.declarations if item.name == "Example.Owner")
        assert [item.name for item in owner.properties] == ["example_value"]

    def test_omitted_docstrings_round_trip_without_changing_other_declarations(
        self, reusable_source: SourceFile
    ) -> None:
        source = reusable_source
        document = source.model_dump(mode="json")
        records = document["functions"] or document["declarations"][0]["methods"]
        records[0].pop("docstring")

        restored = SourceFile.model_validate(document)
        first, second = restored.canonical_callables()

        assert first.docstring == ""
        assert "docstring" not in first.model_dump(exclude_unset=True)
        assert "docstring" in second.model_dump(exclude_unset=True)
        assert restored.model_dump_json() == source.model_dump_json()
        assert SourceFile.model_validate_json(restored.model_dump_json(exclude_unset=True)) == restored

    @pytest.mark.parametrize("deep", (False, True))
    def test_copy_updates_preserve_the_original_omitted_fields(self, reusable_source: SourceFile, deep: bool) -> None:
        source = reusable_source
        document = source.model_dump(mode="json")
        records = document["functions"] or document["declarations"][0]["methods"]
        records[0].pop("docstring")
        original = SourceFile.model_validate(document).canonical_callables()[0]

        copied = original.model_copy(update={"docstring": "example documentation"}, deep=deep)

        assert copied.docstring == "example documentation"
        assert copied.model_dump(exclude_unset=True)["docstring"] == "example documentation"
        assert original.docstring == ""
        assert "docstring" not in original.model_dump(exclude_unset=True)

    @pytest.mark.parametrize("field", ("default", "is_optional", "is_by_reference", "binding"))
    def test_parameter_metadata_requires_complete_explicit_state(self, field: str) -> None:
        valid = {
            "binding": {"kind": "named", "name": "example"},
            "kind": "positional_only",
            "default": {"kind": "absent"},
            "is_optional": False,
            "is_by_reference": False,
            "type": {"root": {"form": {"kind": "absent"}, "children": []}, "limitations": []},
        }
        invalid = {key: value for key, value in valid.items() if key != field}
        with pytest.raises(ValidationError):
            SourceParameter.model_validate(invalid)
        assert SourceParameter.model_validate(valid).model_dump(mode="json") == valid

    def test_external_manifest_rejects_a_changed_digest(self, reusable_map: CodeMap) -> None:
        manifest = reusable_map.extraction.manifest
        changed = manifest.model_copy(update={"digest": "0" * 64})

        with pytest.raises(CodeValidationError) as raised:
            SourceManifest.model_validate_json(changed.to_json())

        assert raised.value.violation is CodeViolation.INVALID_SOURCE_MANIFEST_DIGEST

    def test_external_manifest_rejects_duplicate_source_identity(self, reusable_map: CodeMap) -> None:
        manifest = reusable_map.extraction.manifest
        changed = manifest.model_copy(update={"sources": (manifest.sources[0], manifest.sources[0])})

        with pytest.raises(CodeValidationError) as raised:
            SourceManifest.model_validate_json(changed.to_json())

        assert raised.value.violation is CodeViolation.DUPLICATE_SOURCE_IDENTITY

    def test_external_manifest_rejects_noncanonical_source_order(self, reusable_map: CodeMap) -> None:
        manifest = reusable_map.extraction.manifest
        changed = manifest.model_copy(update={"sources": tuple(reversed(manifest.sources))})

        with pytest.raises(CodeValidationError) as raised:
            SourceManifest.model_validate_json(changed.to_json())

        assert raised.value.violation is CodeViolation.NON_CANONICAL_SOURCE_ARTIFACTS

    def test_identity_hashing_tracks_value_equality_and_copies(self, reusable_map: CodeMap) -> None:
        code_map = reusable_map
        source = next(iter(code_map.extraction.files.values()))
        identity = source.canonical_callables()[0].declaration_id
        restored = TypeAdapter(DeclarationIdentity).validate_json(TypeAdapter(DeclarationIdentity).dump_json(identity))
        changed = replace(identity, ordinal=identity.ordinal + 1)
        identities = {identity: "original", changed: "changed"}

        assert hash(identity) == hash(restored)
        assert identities[restored] == "original"
        assert identities[changed] == "changed"
        assert changed.canonical() != identity.canonical()

    def test_scope_record_serializes_its_default_discriminator(self, reusable_source: SourceFile) -> None:
        source = reusable_source
        scope = SourceDeclarationScope(declaration_id=source.canonical_callables()[0].declaration_id)
        adapter = TypeAdapter(SourceDeclarationScope)

        document = adapter.dump_json(scope, exclude_unset=True)

        assert adapter.dump_python(scope, exclude_unset=True)["kind"] == "declaration"
        assert adapter.validate_json(document) == scope

    def test_replaced_placement_preserves_value_hashing_and_original_scope(self, reusable_source: SourceFile) -> None:
        source = reusable_source
        first, second = source.canonical_callables()
        placement = replace(first.placement, lexical_scope=SourceDeclarationScope(declaration_id=second.declaration_id))
        adapter = TypeAdapter(SourcePlacement)
        restored = adapter.validate_json(adapter.dump_json(placement))

        expected = SourceScopeKind.FILE if source.functions else SourceScopeKind.DECLARATION
        assert first.placement.lexical_scope.kind is expected
        assert placement.lexical_scope.kind is SourceScopeKind.DECLARATION
        assert hash(placement) == hash(restored)
        assert placement == restored
        assert first.placement != restored

    @pytest.mark.parametrize("kind", ("file", "unknown", None, 1))
    def test_scope_record_rejects_an_invalid_discriminator(self, reusable_source: SourceFile, kind: object) -> None:
        source = reusable_source

        with pytest.raises(ValidationError) as raised:
            TypeAdapter(SourceDeclarationScope).validate_python(
                {"kind": kind, "declaration_id": source.canonical_callables()[0].declaration_id}
            )

        assert raised.value.errors()[0]["type"] == "literal_error"

    @pytest.mark.parametrize("deep", (False, True))
    @pytest.mark.parametrize(
        ("field", "value"),
        (
            ("source_id", "example-other.py"),
            ("family", DeclarationFamily.TYPE),
            ("qualified_name", "example.other"),
            ("ordinal", 9999),
            ("content_digest", "1" * 64),
        ),
    )
    def test_copied_identity_retains_hash_lookup_after_each_field_changes(
        self, reusable_source: SourceFile, field: str, value: object, deep: bool
    ) -> None:
        source = reusable_source
        identity = source.canonical_callables()[0].declaration_id
        original = {identity: "original"}

        changed = replace(deepcopy(identity) if deep else copy(identity), **{field: value})
        restored = TypeAdapter(DeclarationIdentity).validate_json(TypeAdapter(DeclarationIdentity).dump_json(changed))

        assert changed != identity
        assert {changed: "changed"}[restored] == "changed"
        assert restored not in original
        assert original[identity] == "original"

    @pytest.mark.parametrize("self_cycle", (False, True))
    def test_external_document_rejects_cyclic_lexical_ownership(
        self, reusable_source: SourceFile, self_cycle: bool
    ) -> None:
        source = reusable_source
        first, second = source.canonical_callables()
        first_scope = SourceDeclarationScope(
            declaration_id=first.declaration_id if self_cycle else second.declaration_id
        )
        second_scope = SourceDeclarationScope(declaration_id=first.declaration_id)
        items = (
            first.model_copy(update={"placement": replace(first.placement, lexical_scope=first_scope)}),
            second.model_copy(update={"placement": replace(second.placement, lexical_scope=second_scope)}),
        )
        if source.functions:
            changed = source.model_copy(update={"functions": items})
        else:
            owner = source.declarations[0].model_copy(update={"methods": items})
            changed = source.model_copy(update={"declarations": (owner,)})

        with pytest.raises(CodeValidationError) as raised:
            SourceFile.model_validate_json(changed.to_json())

        assert raised.value.violation is CodeViolation.CYCLIC_LEXICAL_SCOPE

    @pytest.mark.parametrize("deep", (False, True))
    def test_structural_copies_observe_their_own_callables_and_placements(
        self, reusable_map: CodeMap, deep: bool
    ) -> None:
        code_map = reusable_map
        source = next(iter(code_map.extraction.files.values()))
        original_callables = source.canonical_callables()
        original_placements = source.declaration_placements()

        if source.functions:
            changed = source.model_copy(update={"functions": source.functions[1:]}, deep=deep)
            emptied = changed.model_copy(update={"functions": ()}, deep=deep)
        else:
            owner = source.declarations[0]
            updated = owner.model_copy(update={"methods": owner.methods[1:]}, deep=deep)
            changed = source.model_copy(update={"declarations": (updated,)}, deep=deep)
            emptied = changed.model_copy(update={"declarations": ()}, deep=deep)
        assert tuple(item.name for item in changed.canonical_callables()) == ("example_second",)
        assert {identity for identity, _ in changed.declaration_placements()} == {
            identity for identity, _ in original_placements if identity != original_callables[0].declaration_id
        }
        assert emptied.canonical_callables() == ()
        assert emptied.declaration_placements() == ()
        assert source.canonical_callables() == original_callables
        assert source.declaration_placements() == original_placements

    def test_external_documents_still_reject_foreign_capture_identity(self, reusable_map: CodeMap) -> None:
        code_map = reusable_map
        source_id, source = next(iter(code_map.extraction.files.items()))
        function = source.canonical_callables()[0]
        changed_function = function.model_copy(
            update={"declaration_id": replace(function.declaration_id, content_digest="0" * 64)}
        )
        if source.functions:
            changed_source = source.model_copy(update={"functions": (changed_function,), "exports": []})
        else:
            owner = source.declarations[0].model_copy(update={"methods": (changed_function,)})
            changed_source = source.model_copy(update={"declarations": (owner,), "exports": []})
        changed = code_map.model_copy(
            update={
                "extraction": code_map.extraction.model_copy(
                    update={"files": code_map.extraction.files | {source_id: changed_source}}
                )
            }
        )

        with pytest.raises(CodeValidationError) as raised:
            CodeMap.model_validate_json(changed.to_json())

        assert raised.value.violation is CodeViolation.INCONSISTENT_DECLARATION_CAPTURE

    @pytest.mark.parametrize("language", ("python", "typescript", "php", "java", "ruby"))
    def test_derived_views_do_not_change_the_public_document(self, language: str) -> None:
        root = self.repository / "tests/fixtures/implementation_manifest" / language / "no_calls/src"
        code_map = self.application.generate_map(language, str(root), self.scan_policy())
        original = code_map.to_json()
        for source in code_map.extraction.files.values():
            source.canonical_callables()
            source.declaration_placements()

        assert code_map.to_json() == original
        assert CodeMap.model_validate_json(original) == code_map
