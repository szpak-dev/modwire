from wireup import injectable

from ....shared.code.models.capabilities.capability_coverage import CapabilityCoverage
from ....shared.code.models.capabilities.capability_status import CapabilityStatus
from ....shared.code.models.capabilities.fact_capability import FactCapability
from ....shared.code.models.capabilities.relationship_coverage import RelationshipCoverage
from ....shared.code.models.capabilities.relationship_family import RelationshipFamily
from ....shared.code.models.declarations.declaration_identity import DeclarationIdentity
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
from ..models.batch_planner_kind import BatchPlannerKind
from ..models.entrypoints.file_entrypoint import FileExtractorEntrypoint
from ..models.extractor_runtime import ExtractorRuntime
from ..models.native_output_format import NativeOutputFormat


@injectable(as_type=SourceExtractor, qualifier="php")
class PhpExtractor(SourceExtractor):
    runtime: ExtractorRuntime
    batch_config: BatchConfig

    def __init__(self) -> None:
        descriptor = ExtractorDescriptor(
            id="modwire.php.php-parser",
            version="10",
            language="php",
            runtime="php",
            type_forms={
                SourceTypeKind.NAMED: CapabilityStatus.PARTIAL,
                SourceTypeKind.NO_RESULT: CapabilityStatus.SUPPORTED,
                SourceTypeKind.ENUM_MEMBER: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.IMPORTED_MEMBER: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.UNION: CapabilityStatus.SUPPORTED,
                SourceTypeKind.INTERSECTION: CapabilityStatus.SUPPORTED,
                SourceTypeKind.ARRAY: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.TUPLE: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.NULLABLE: CapabilityStatus.SUPPORTED,
                SourceTypeKind.CALLABLE: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.WILDCARD: CapabilityStatus.UNSUPPORTED,
            },
            named_type_arguments=CapabilityStatus.UNSUPPORTED,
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
                SourceWildcardBoundKind.UNBOUNDED: CapabilityStatus.UNSUPPORTED,
                SourceWildcardBoundKind.UPPER: CapabilityStatus.UNSUPPORTED,
                SourceWildcardBoundKind.LOWER: CapabilityStatus.UNSUPPORTED,
            },
        )
        self.runtime = ExtractorRuntime(
            order=2,
            output_format=NativeOutputFormat.INDEXED_JSONL,
            descriptor=descriptor,
            capabilities=(
                CapabilityCoverage(
                    capability=FactCapability.SOURCES,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Every included PHP source is identified and hashed.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.SYMBOLS,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Classes, abstract classes, interfaces, traits, functions, and values are extracted.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.CALLABLES,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Functions, methods, constructors, closures, and arrow functions are extracted.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.CALLS,
                    status=CapabilityStatus.SUPPORTED,
                    explanation=(
                        "Static calls owned by extracted callables are emitted with explicit resolved, external, "
                        "unresolved, or dynamic state."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.PARAMETERS,
                    status=CapabilityStatus.SUPPORTED,
                    explanation=(
                        "Ordered bindings, authored defaults, independent variadic optionality, and by-reference "
                        "markers are preserved."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.TYPE_REFERENCES,
                    status=descriptor.type_reference_status(),
                    explanation=(
                        "Native types preserve names, nullable forms, unions, and intersections; unsupported syntax "
                        "retains local evidence."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.ANNOTATIONS,
                    status=CapabilityStatus.PARTIAL,
                    explanation=(
                        "Class and interface attributes and declared type annotations are extracted; "
                        "attributes on other declarations are not yet emitted."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.MODIFIERS,
                    status=CapabilityStatus.PARTIAL,
                    explanation=(
                        "Authored visibility is separate from defaults and naming conventions; final and readonly "
                        "modifiers are retained."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.ATTRIBUTES,
                    status=CapabilityStatus.SUPPORTED,
                    explanation=(
                        "Declared and promoted property identity, exact declared type, visibility, optionality, "
                        "and member kind are extracted."
                    ),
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
                    explanation="Class and interface inheritance declarations are recorded.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.NAMESPACES,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Authored namespace declarations retain exact identities and lexical placement.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.DECLARATION_KINDS,
                    status=CapabilityStatus.SUPPORTED,
                    explanation=(
                        "Classes, abstract classes, interfaces, and traits publish exact shared declaration kinds."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.COMPOSITION,
                    status=CapabilityStatus.PARTIAL,
                    explanation="Extension and implementation are extracted; trait use is not classified.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.DEPENDENCIES,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Namespace imports are normalized and resolved when targets are present.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.SPANS,
                    status=CapabilityStatus.PARTIAL,
                    explanation="Callable spans are exact; other symbol facts expose line counts.",
                ),
            ),
            relationship_capabilities=(
                RelationshipCoverage(
                    family=RelationshipFamily.DECLARATION,
                    evidence_requirements=RelationshipFamily.DECLARATION.evidence_requirements,
                    semantics=CapabilityStatus.PARTIAL,
                    semantics_explanation=(
                        "Authored extension and implementation relations are preserved without classifying "
                        "trait use or framework conventions."
                    ),
                    inventory=CapabilityStatus.PARTIAL,
                    inventory_explanation=(
                        "Class and interface heritage is emitted, but trait-use relationships are not yet classified."
                    ),
                ),
                RelationshipCoverage(
                    family=RelationshipFamily.MEMBER,
                    evidence_requirements=RelationshipFamily.MEMBER.evidence_requirements,
                    semantics=CapabilityStatus.PARTIAL,
                    semantics_explanation=(
                        "Declared property and callable types and static calls are preserved without resolving "
                        "runtime types or framework ownership."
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
                    semantics=CapabilityStatus.SUPPORTED,
                    semantics_explanation=(
                        "Authored namespace imports are normalized with explicit resolution state; dynamic "
                        "loading is excluded."
                    ),
                    inventory=CapabilityStatus.SUPPORTED,
                    inventory_explanation=(
                        "Every authored namespace import in included PHP sources is emitted deterministically."
                    ),
                ),
            ),
            file_extensions=(".php",),
            command=("php",),
            version_arguments=("--version",),
            entrypoint=FileExtractorEntrypoint(
                package="modwire.extraction.extractors.resources",
                path="php/script.php",
                arguments=(),
            ),
        )

        self.batch_config = BatchConfig(
            size=500,
            parallel_threshold=200,
            parallel_size=200,
            max_workers=16,
            planner=BatchPlannerKind.BALANCED,
        )

    def import_identities(self, files: dict[FileId, SourceFile]) -> dict[FileId, tuple[ImportIdentity, ...]]:
        return {file_id: (source_file.import_identity,) for file_id, source_file in files.items()}

    def qualified_type_targets(
        self, files: dict[FileId, SourceFile]
    ) -> dict[FileId, dict[str, tuple[DeclarationIdentity, ...]]]:
        declarations: dict[str, list[DeclarationIdentity]] = {}
        for source in files.values():
            for item in source.declarations:
                declarations.setdefault(item.name.lower(), []).append(item.declaration_id)
        targets: dict[FileId, dict[str, tuple[DeclarationIdentity, ...]]] = {}
        for file_id, source in files.items():
            aliases: dict[str, list[str]] = {}
            for imported in source.imports:
                for symbol in imported.imported_symbols:
                    alias = symbol.alias if symbol.is_aliased else symbol.name
                    aliases.setdefault(alias.lower(), []).append(imported.normalized_path.replace("/", ".").lower())
            candidates: dict[str, tuple[DeclarationIdentity, ...]] = {}
            for name in source.external_type_names():
                path = name.lower().replace("\\", ".")
                root, separator, rest = path.partition(".")
                if not root:
                    path = rest
                elif len(source.namespaces) > 1:
                    continue
                elif root in aliases:
                    if len(aliases[root]) != 1:
                        continue
                    path = aliases[root][0] + separator + rest
                elif source.namespaces:
                    namespace = source.namespaces[0].qualified_name.lower()
                    path = namespace + "." + (rest if root == "namespace" else path)
                if path in declarations:
                    candidates[name] = tuple(declarations[path])
            targets[file_id] = candidates
        return targets
