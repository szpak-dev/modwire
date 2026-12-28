from wireup import injectable

from ....shared.code.models.capabilities.capability_coverage import CapabilityCoverage
from ....shared.code.models.capabilities.capability_status import CapabilityStatus
from ....shared.code.models.capabilities.fact_capability import FactCapability
from ....shared.code.models.capabilities.relationship_coverage import RelationshipCoverage
from ....shared.code.models.capabilities.relationship_family import RelationshipFamily
from ....shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ....shared.code.models.declarations.source_namespace_kind import SourceNamespaceKind
from ....shared.code.models.declarations.source_scope_kind import SourceScopeKind
from ....shared.code.models.maps.extractor_descriptor import ExtractorDescriptor
from ....shared.code.models.source_types.callable_parameter_mode import SourceCallableTypeParameterMode
from ....shared.code.models.source_types.kind import SourceTypeKind
from ....shared.code.models.source_types.tuple_element_mode import SourceTupleElementMode
from ....shared.code.models.source_types.wildcard_bound_kind import SourceWildcardBoundKind
from ....shared.code.models.sources.file_id import FileId
from ....shared.code.models.sources.import_identity import ImportIdentity
from ....shared.code.models.sources.source_file import SourceFile
from ..domain import SourceExtractor
from ..models.batch_config import BatchConfig
from ..models.entrypoints.file_entrypoint import FileExtractorEntrypoint
from ..models.extractor_runtime import ExtractorRuntime
from ..models.native_output_format import NativeOutputFormat


@injectable(as_type=SourceExtractor, qualifier="java")
class JavaExtractor(SourceExtractor):
    runtime: ExtractorRuntime
    batch_config: BatchConfig

    def __init__(self) -> None:
        descriptor = ExtractorDescriptor(
            id="modwire.java.javaparser",
            version="9",
            language="java",
            runtime="java",
            type_forms={
                SourceTypeKind.NAMED: CapabilityStatus.PARTIAL,
                SourceTypeKind.NO_RESULT: CapabilityStatus.SUPPORTED,
                SourceTypeKind.ENUM_MEMBER: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.IMPORTED_MEMBER: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.UNION: CapabilityStatus.PARTIAL,
                SourceTypeKind.INTERSECTION: CapabilityStatus.PARTIAL,
                SourceTypeKind.ARRAY: CapabilityStatus.SUPPORTED,
                SourceTypeKind.TUPLE: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.NULLABLE: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.CALLABLE: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.WILDCARD: CapabilityStatus.SUPPORTED,
            },
            named_type_arguments=CapabilityStatus.PARTIAL,
            named_type_resolution=CapabilityStatus.PARTIAL,
            callable_parameter_modes={
                SourceCallableTypeParameterMode.ORDERED: CapabilityStatus.UNSUPPORTED,
                SourceCallableTypeParameterMode.UNSPECIFIED: CapabilityStatus.UNSUPPORTED,
            },
            tuple_element_modes={
                SourceTupleElementMode.FIXED: CapabilityStatus.UNSUPPORTED,
                SourceTupleElementMode.REPEATED: CapabilityStatus.UNSUPPORTED,
            },
            wildcard_bounds={
                SourceWildcardBoundKind.UNBOUNDED: CapabilityStatus.SUPPORTED,
                SourceWildcardBoundKind.UPPER: CapabilityStatus.SUPPORTED,
                SourceWildcardBoundKind.LOWER: CapabilityStatus.SUPPORTED,
            },
        )
        self.runtime = ExtractorRuntime(
            order=3,
            output_format=NativeOutputFormat.INDEXED_JSONL,
            descriptor=descriptor,
            capabilities=(
                CapabilityCoverage(
                    capability=FactCapability.SOURCES,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Every included Java source is identified and hashed.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.SYMBOLS,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Classes, interfaces, records, enums, and annotation declarations are extracted.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.CALLABLES,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Constructors, methods, and annotation elements are extracted.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.CALLS,
                    status=CapabilityStatus.SUPPORTED,
                    explanation=(
                        "Static method and constructor calls owned by extracted callables are emitted with explicit "
                        "resolved, external, unresolved, or dynamic state."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.PARAMETERS,
                    status=CapabilityStatus.SUPPORTED,
                    explanation=(
                        "Ordered positional bindings and variadic optionality are preserved; parameter types have "
                        "independent local evidence."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.TYPE_REFERENCES,
                    status=descriptor.type_reference_status(),
                    explanation=(
                        "Native types preserve generic arguments, arrays, wildcard bounds, and compositions; "
                        "unsupported children retain local evidence."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.ANNOTATIONS,
                    status=CapabilityStatus.PARTIAL,
                    explanation="Declaration annotations and exact declared types are extracted without evaluation.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.MODIFIERS,
                    status=CapabilityStatus.PARTIAL,
                    explanation=(
                        "Authored visibility is separate from package and language defaults; authored final modifiers "
                        "are retained."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.ATTRIBUTES,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Fields, record components, enum constants, and annotation elements are extracted.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.ASSIGNED_VALUES,
                    status=CapabilityStatus.PARTIAL,
                    explanation=(
                        "Authored property initializer expressions and unassigned declarations are preserved without "
                        "resolving runtime values."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.INHERITANCE,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Declared extension and implementation relations are recorded.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.NAMESPACES,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Authored package declarations are extracted.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.DECLARATION_KINDS,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Java declaration forms publish exact shared declaration kinds.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.COMPOSITION,
                    status=CapabilityStatus.PARTIAL,
                    explanation="Extension and implementation are extracted; permits relations are not yet emitted.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.DEPENDENCIES,
                    status=CapabilityStatus.PARTIAL,
                    explanation=(
                        "Exact imports resolve internally; wildcard and implicit dependencies remain unresolved."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.SPANS,
                    status=CapabilityStatus.PARTIAL,
                    explanation="Callable spans are exact; other declarations expose line counts.",
                ),
            ),
            relationship_capabilities=(
                RelationshipCoverage(
                    family=RelationshipFamily.DECLARATION,
                    evidence_requirements=RelationshipFamily.DECLARATION.evidence_requirements,
                    semantics=CapabilityStatus.PARTIAL,
                    semantics_explanation=(
                        "Authored extension and implementation relations are preserved without permits, "
                        "annotation-processor, or framework inference."
                    ),
                    inventory=CapabilityStatus.PARTIAL,
                    inventory_explanation=(
                        "Extension and implementation clauses are emitted, but permits relationships are not available."
                    ),
                ),
                RelationshipCoverage(
                    family=RelationshipFamily.MEMBER,
                    evidence_requirements=RelationshipFamily.MEMBER.evidence_requirements,
                    semantics=CapabilityStatus.PARTIAL,
                    semantics_explanation=(
                        "Declared member and callable types and static calls are preserved without classpath, "
                        "generated-code, or framework inference."
                    ),
                    inventory=CapabilityStatus.PARTIAL,
                    inventory_explanation=(
                        "Declared type and static-call evidence is emitted, but assigned-value relationship "
                        "evidence is not available."
                    ),
                ),
                RelationshipCoverage(
                    family=RelationshipFamily.DEPENDENCY,
                    evidence_requirements=RelationshipFamily.DEPENDENCY.evidence_requirements,
                    semantics=CapabilityStatus.PARTIAL,
                    semantics_explanation=(
                        "Exact imports are normalized, while wildcard, implicit same-package, classpath, and "
                        "generated dependencies remain unresolved."
                    ),
                    inventory=CapabilityStatus.PARTIAL,
                    inventory_explanation=(
                        "Authored exact imports are emitted, but wildcard and implicit dependency inventory "
                        "is incomplete."
                    ),
                ),
            ),
            file_extensions=(".java",),
            command=("java",),
            version_arguments=("--version",),
            entrypoint=FileExtractorEntrypoint(
                package="modwire.extraction.extractors.resources",
                path="java/script.jar",
                arguments=("-jar",),
            ),
        )

        self.batch_config = BatchConfig(
            size=10000,
            max_workers=1,
        )

    def import_identities(self, files: dict[FileId, SourceFile]) -> dict[FileId, tuple[ImportIdentity, ...]]:
        return {file_id: self.file_import_identities(source_file) for file_id, source_file in files.items()}

    def file_import_identities(self, source_file: SourceFile) -> tuple[ImportIdentity, ...]:
        identities = {source_file.import_identity}
        identities.update(ImportIdentity(item.name.replace(".", "/")) for item in source_file.declarations)
        return tuple(sorted(identities, key=str))

    def qualified_type_targets(
        self, files: dict[FileId, SourceFile]
    ) -> dict[FileId, dict[str, tuple[DeclarationIdentity, ...]]]:
        declarations: dict[str, list[DeclarationIdentity]] = {}
        for source in files.values():
            for item in source.declarations:
                if item.placement.lexical_scope.kind is SourceScopeKind.FILE:
                    declarations.setdefault(item.name, []).append(item.declaration_id)
        targets: dict[FileId, dict[str, tuple[DeclarationIdentity, ...]]] = {}
        for file_id, source in files.items():
            package = "".join(
                namespace.qualified_name + "."
                for namespace in source.namespaces
                if namespace.kind is SourceNamespaceKind.PACKAGE
            )
            imports: dict[str, set[str]] = {}
            for imported in source.imports:
                for symbol in imported.imported_symbols:
                    if not symbol.is_star and imported.normalized_path == imported.path.replace(".", "/"):
                        imports.setdefault(symbol.name, set()).add(str(imported.path))
            candidates: dict[str, tuple[DeclarationIdentity, ...]] = {}
            for name in source.external_type_names():
                root, separator, rest = name.partition(".")
                if root in imports:
                    paths = imports[root]
                    if len(paths) != 1:
                        candidates[name] = ()
                        continue
                    path = next(iter(paths)) + separator + rest
                else:
                    path = name if separator else package + name
                candidates[name] = tuple(declarations[path]) if path in declarations else ()
            targets[file_id] = candidates
        return targets
