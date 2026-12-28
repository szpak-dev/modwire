import json
import shutil
import subprocess
from collections.abc import Hashable, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from importlib import resources
from itertools import batched, chain, repeat
from pathlib import Path
from tempfile import TemporaryFile
from typing import BinaryIO, Never

from pydantic import ValidationError
from wireup import injectable

from ....extraction.extractors.models.duplicate_identity_error import DuplicateIdentityError
from ....extraction.extractors.models.extraction_request import ExtractionRequest
from ....extraction.extractors.models.extractor_error import ExtractorError
from ....extraction.extractors.models.extractor_failure_document import ExtractorFailureDocument
from ....extraction.extractors.models.extractor_runtime import ExtractorRuntime
from ....extraction.extractors.models.native_output_format import NativeOutputFormat
from ....extraction.extractors.models.source_parse_error import SourceParseError
from ....shared.code.contracts.identity_resolver import IdentityResolver
from ....shared.code.models.failures.code_validation_error import CodeValidationError
from ....shared.code.models.immutable_code_record import ImmutableCodeRecord
from ....shared.code.models.immutable_code_value import ImmutableCodeValue
from ....shared.code.models.sources.file_id import FileId
from ....shared.code.models.sources.identity_kind import IdentityKind
from ....shared.code.models.sources.import_identity import ImportIdentity
from ....shared.code.models.sources.scan_policy import ScanPolicy
from ....shared.code.models.sources.source_extraction import SourceExtraction
from ....shared.code.models.sources.source_file import SourceFile
from ....shared.values.models.value_reuse import ValueReuse
from ..batching.planner import SourceBatchPlanner
from ..domain import SourceReader
from ..models.extractor_contract_error import ExtractorContractError
from ..models.extractor_contract_violation import ExtractorContractViolation
from ..models.extractor_execution_error import ExtractorExecutionError
from ..models.extractor_resource_error import ExtractorResourceError
from ..models.extractor_unavailable_error import ExtractorUnavailableError
from ..models.file_scan_limit import FileScanLimit
from ..models.source_access_error import SourceAccessError
from ..models.source_entry import SourceEntry
from ..models.source_observation import SourceObservation
from ..models.source_observation_invalidated_error import SourceObservationInvalidatedError
from ..transport.output_reader import ExtractorBatchOutputReader
from ..transport.source_file_factory import SourceFileFactory
from .file_content_reader import FileContentReader
from .file_scanner import FileScanner
from .source_file_selection import SourceFileSelection
from .source_manifest_builder import SourceManifestBuilder


@injectable(as_type=SourceReader)
@dataclass(frozen=True)
class BatchSourceReader(SourceReader):
    identities: IdentityResolver
    files: SourceFileFactory
    scanner: FileScanner
    content: FileContentReader
    manifests: SourceManifestBuilder
    output: ExtractorBatchOutputReader
    planners: Mapping[Hashable, SourceBatchPlanner]

    def ensure_available(self, runtime: ExtractorRuntime) -> None:
        executable = runtime.command[0]
        if shutil.which(executable) is None:
            raise ExtractorUnavailableError(runtime.descriptor.language, executable)

    def has_source_files(self, request: ExtractionRequest, policy: ScanPolicy) -> bool:
        root = self.scanner.resolve_root(request.root)
        discovery = self.scanner.discover(
            root, policy, SourceFileSelection(request.runtime.file_extensions), FileScanLimit.FIRST_MATCH
        )
        return bool(discovery.paths)

    def extract_source(self, request: ExtractionRequest, policy: ScanPolicy) -> SourceExtraction:
        observation = self.observe(request, policy)
        files = self.extract_observed_entries(observation, tuple(entry.source_id for entry in observation.entries))
        import_identities: dict[ImportIdentity, FileId] = {}
        for file_id, source_file in files.items():
            existing = import_identities.get(source_file.import_identity)
            if existing is not None:
                raise DuplicateIdentityError(IdentityKind.IMPORT, source_file.import_identity, existing, file_id)
            import_identities[source_file.import_identity] = file_id
        return SourceExtraction.model_construct(
            files=files,
            import_identities=import_identities,
            manifest=observation.manifest,
            files_found=observation.files_found,
            files_excluded=observation.files_excluded,
            directories_pruned=observation.directories_pruned,
        ).validate_manifest_sources()

    def observe(self, request: ExtractionRequest, policy: ScanPolicy) -> SourceObservation:
        resolved_root = self.scanner.resolve_root(request.root)
        request = request.model_copy(update={"root": str(resolved_root)})
        discovery = self.scanner.discover(
            resolved_root, policy, SourceFileSelection(request.runtime.file_extensions), FileScanLimit.COMPLETE
        )
        with ThreadPoolExecutor(max_workers=request.batch_config.max_workers) as executor:
            groups = (
                map(self.observe_entry, repeat(resolved_root), paths) for paths in batched(discovery.paths, 32)
            )
            entries = tuple(chain.from_iterable(executor.map(tuple[SourceEntry, ...], groups)))
        runtime = self.manifests.observe(request)
        return SourceObservation.model_construct(
            request=request,
            entries=entries,
            files_found=len(discovery.paths),
            files_excluded=discovery.files_excluded,
            directories_pruned=discovery.directories_pruned,
            manifest=self.manifests.build(policy, runtime, entries),
        )

    def extract_entries(
        self, observation: SourceObservation, source_ids: tuple[FileId, ...]
    ) -> dict[FileId, SourceFile]:
        self.validate_observation(observation)
        return self.extract_observed_entries(observation, source_ids)

    def extract_observed_entries(
        self, observation: SourceObservation, source_ids: tuple[FileId, ...]
    ) -> dict[FileId, SourceFile]:
        request = observation.request
        requested = set(source_ids)
        entries = tuple(entry for entry in observation.entries if entry.source_id in requested)
        if len(entries) != len(requested):
            missing = tuple(sorted(requested - {entry.source_id for entry in entries}, key=str))
            raise ExtractorContractError(
                request.runtime.descriptor.language,
                ExtractorContractViolation.SOURCE_SET_MISMATCH,
                missing,
                (),
                (),
                "source observation does not contain requested identities",
            )
        root = Path(request.root)
        files: dict[FileId, SourceFile] = {}
        plan = self.planners[request.batch_config.planner].plan(entries, request.batch_config)
        try:
            if plan.parallel:
                with ThreadPoolExecutor(max_workers=request.batch_config.max_workers) as executor:
                    for extracted in executor.map(self._extract_batch, repeat(request), repeat(root), plan.batches):
                        self._merge_files(files, extracted)
            else:
                for batch_entries in plan.batches:
                    self._merge_files(files, self._extract_batch(request, root, batch_entries))
        except (ExtractorError, SourceAccessError):
            self.validate_observation(observation)
            raise
        self.validate_observation(observation)
        return {entry.source_id: files[entry.source_id] for entry in entries}

    def validate_observation(self, observation: SourceObservation) -> None:
        root = Path(observation.request.root)
        discovery = self.scanner.discover(
            root,
            observation.manifest.policy,
            SourceFileSelection(observation.request.runtime.file_extensions),
            FileScanLimit.COMPLETE,
        )
        with ThreadPoolExecutor(max_workers=observation.request.batch_config.max_workers) as executor:
            groups = (map(self.content.read_digest, paths) for paths in batched(discovery.paths, 32))
            digests = chain.from_iterable(executor.map(tuple[str, ...], groups))
            current = {
                path.relative_to(root).as_posix(): content_digest
                for path, content_digest in zip(discovery.paths, digests, strict=True)
            }
        observed = {entry.relative_path: (entry.source_id, entry.content_digest) for entry in observation.entries}
        added = tuple(
            sorted(
                (self.identities.file_id(str(root), str(root / path)) for path in current.keys() - observed.keys()),
                key=str,
            )
        )
        removed = tuple(sorted((observed[path][0] for path in observed.keys() - current.keys()), key=str))
        changed = tuple(
            sorted(
                (observed[path][0] for path in current.keys() & observed.keys() if current[path] != observed[path][1]),
                key=str,
            )
        )
        if added or removed or changed:
            raise SourceObservationInvalidatedError(added, removed, changed)

    def _extract_batch(
        self,
        request: ExtractionRequest,
        root: Path,
        entries: tuple[SourceEntry, ...],
    ) -> dict[FileId, SourceFile]:
        if not entries:
            return {}
        runtime = request.runtime
        entrypoint = runtime.entrypoint
        try:
            script_path = Path(str(resources.files(entrypoint.package).joinpath(entrypoint.path)))
        except (ImportError, OSError) as error:
            raise ExtractorResourceError(runtime.descriptor.language, entrypoint.path) from error
        if not script_path.is_file():
            raise ExtractorResourceError(runtime.descriptor.language, str(script_path))
        paths_by_source_id = {entry.source_id: entry.path for entry in entries}
        command = [*runtime.command, *entrypoint.command_arguments(script_path), "--batch", str(root)]
        return self.run_batch(runtime, command, paths_by_source_id, str(root))

    def run_batch(
        self, runtime: ExtractorRuntime, command: list[str], sources: Mapping[FileId, str], root: str
    ) -> dict[FileId, SourceFile]:
        language = runtime.descriptor.language
        try:
            with TemporaryFile() as diagnostics:
                with subprocess.Popen(
                    command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=diagnostics, bufsize=65536
                ) as process:
                    reuse = ValueReuse[ImmutableCodeValue | ImmutableCodeRecord](
                        indexed=runtime.output_format is NativeOutputFormat.INDEXED_JSONL
                    )
                    extracted: dict[FileId, SourceFile] = {}
                    seen_source_ids: set[FileId] = set()
                    duplicate_source_ids: set[FileId] = set()
                    try:
                        if process.stdin is None or process.stdout is None:
                            raise ExtractorExecutionError(language, -1, "extractor process pipes are unavailable")
                        try:
                            process.stdin.write(json.dumps(sources).encode("utf-8"))
                            process.stdin.close()
                            decoder = self.output.create(reuse)
                            for line in process.stdout:
                                with self.files.collect_enum_member_references() as references:
                                    source_id, parsed = decoder.read(line)
                                    if source_id in seen_source_ids:
                                        duplicate_source_ids.add(source_id)
                                    else:
                                        seen_source_ids.add(source_id)
                                        if source_id in sources:
                                            extracted[source_id] = self.files.create(
                                                source_id,
                                                self.identities.import_identity(root, sources[source_id]),
                                                parsed,
                                                references,
                                            )
                                del parsed
                        except (ValidationError, CodeValidationError, BrokenPipeError):
                            for _ in process.stdout:
                                pass
                            self.validate_process(language, process, diagnostics)
                            raise
                        self.validate_process(language, process, diagnostics)
                        if duplicate_source_ids:
                            raise ExtractorContractError(
                                language,
                                ExtractorContractViolation.DUPLICATE_SOURCE_IDENTITY,
                                (),
                                (),
                                tuple(sorted(duplicate_source_ids, key=str)),
                                "extractor output contains duplicate source identities",
                            )
                        expected = set(sources)
                        if seen_source_ids != expected:
                            raise ExtractorContractError(
                                language,
                                ExtractorContractViolation.SOURCE_SET_MISMATCH,
                                tuple(sorted(expected - seen_source_ids, key=str)),
                                tuple(sorted(seen_source_ids - expected, key=str)),
                                (),
                                "extractor output identities do not match the requested batch",
                            )
                        return extracted
                    finally:
                        reuse.clear()
                        if process.poll() is None:
                            process.kill()
                        process.wait()
        except OSError as error:
            raise ExtractorExecutionError(language, -1, str(error)) from error
        except ValidationError as error:
            raise ExtractorContractError(
                language,
                ExtractorContractViolation.INVALID_OUTPUT,
                (),
                (),
                (),
                str(error),
            ) from error

    def validate_process(self, language: str, process: subprocess.Popen[bytes], diagnostics: BinaryIO) -> None:
        exit_code = process.wait()
        if exit_code == 0:
            return
        diagnostics.seek(0)
        try:
            message = diagnostics.read().decode("utf-8").strip()
        except UnicodeDecodeError as error:
            raise ExtractorExecutionError(language, exit_code, f"invalid UTF-8 stderr: {error}") from error
        execution_error = ExtractorExecutionError(language, exit_code, message)
        marker = "modwire-error:"
        failure_documents = tuple(line.removeprefix(marker) for line in message.splitlines() if line.startswith(marker))
        if failure_documents:
            if len(failure_documents) != 1:
                raise ExtractorContractError(
                    language,
                    ExtractorContractViolation.INVALID_OUTPUT,
                    (),
                    (),
                    (),
                    "extractor emitted multiple failure documents",
                ) from execution_error
            self.raise_extractor_failure(failure_documents[0], execution_error)
        raise execution_error

    def raise_extractor_failure(self, document: str, execution_error: ExtractorExecutionError) -> Never:
        try:
            failure = ExtractorFailureDocument.model_validate_json(document)
        except ValidationError as error:
            raise ExtractorContractError(
                execution_error.language,
                ExtractorContractViolation.INVALID_OUTPUT,
                (),
                (),
                (),
                str(error),
            ) from error
        if failure.language != execution_error.language:
            raise ExtractorContractError(
                execution_error.language,
                ExtractorContractViolation.INVALID_OUTPUT,
                (),
                (),
                (),
                "extractor failure document language does not match its runtime",
            ) from execution_error
        raise SourceParseError(
            failure.language,
            failure.path,
            failure.line,
            failure.column,
            failure.diagnostic,
        ) from execution_error

    def _merge_files(self, files: dict[FileId, SourceFile], extracted: dict[FileId, SourceFile]) -> None:
        for file_id, source_file in extracted.items():
            if file_id in files:
                raise DuplicateIdentityError(IdentityKind.FILE, file_id, file_id, file_id)
            files[file_id] = source_file

    def observe_entry(self, root: Path, path: Path) -> SourceEntry:
        content = self.content.read(path)
        line_count = content.count(b"\n")
        if b"\r" in content:
            line_count += content.count(b"\r") - content.count(b"\r\n")
        if content and not content.endswith((b"\n", b"\r")):
            line_count += 1
        return SourceEntry(
            source_id=self.identities.file_id(str(root), str(path)),
            relative_path=path.relative_to(root).as_posix(),
            content_digest=self.content.digest(content),
            path=str(path),
            line_count=line_count,
        )
