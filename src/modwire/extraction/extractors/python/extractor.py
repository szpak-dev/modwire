import sys

from wireup import injectable

from ....shared.code.models.capabilities.capability_coverage import CapabilityCoverage
from ....shared.code.models.capabilities.capability_status import CapabilityStatus
from ....shared.code.models.capabilities.fact_capability import FactCapability
from ....shared.code.models.capabilities.relationship_coverage import RelationshipCoverage
from ....shared.code.models.capabilities.relationship_family import RelationshipFamily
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
from ..models.entrypoints.module_entrypoint import ModuleExtractorEntrypoint
from ..models.extractor_runtime import ExtractorRuntime
from ..models.native_output_format import NativeOutputFormat
from .semantics.policies.import_identity_policy import PythonImportIdentityPolicy


@injectable(as_type=SourceExtractor, qualifier="python")
class PythonExtractor(SourceExtractor):
    runtime: ExtractorRuntime
    batch_config: BatchConfig
    identities: PythonImportIdentityPolicy

    def __init__(self, identities: PythonImportIdentityPolicy) -> None:
        self.identities = identities
        descriptor = ExtractorDescriptor(
            id="modwire.python.ast",
            version="15",
            language="python",
            runtime="python",
            type_forms={
                SourceTypeKind.NAMED: CapabilityStatus.PARTIAL,
                SourceTypeKind.NO_RESULT: CapabilityStatus.SUPPORTED,
                SourceTypeKind.ENUM_MEMBER: CapabilityStatus.PARTIAL,
                SourceTypeKind.IMPORTED_MEMBER: CapabilityStatus.PARTIAL,
                SourceTypeKind.UNION: CapabilityStatus.SUPPORTED,
                SourceTypeKind.INTERSECTION: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.ARRAY: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.TUPLE: CapabilityStatus.SUPPORTED,
                SourceTypeKind.NULLABLE: CapabilityStatus.SUPPORTED,
                SourceTypeKind.CALLABLE: CapabilityStatus.PARTIAL,
                SourceTypeKind.WILDCARD: CapabilityStatus.UNSUPPORTED,
            },
            named_type_arguments=CapabilityStatus.PARTIAL,
            named_type_resolution=CapabilityStatus.PARTIAL,
            callable_parameter_modes={
                SourceCallableTypeParameterMode.ORDERED: CapabilityStatus.SUPPORTED,
                SourceCallableTypeParameterMode.UNSPECIFIED: CapabilityStatus.SUPPORTED,
            },
            tuple_element_modes={
                SourceTupleElementMode.FIXED: CapabilityStatus.SUPPORTED,
                SourceTupleElementMode.REPEATED: CapabilityStatus.SUPPORTED,
            },
            wildcard_bounds={
                SourceWildcardBoundKind.UNBOUNDED: CapabilityStatus.UNSUPPORTED,
                SourceWildcardBoundKind.UPPER: CapabilityStatus.UNSUPPORTED,
                SourceWildcardBoundKind.LOWER: CapabilityStatus.UNSUPPORTED,
            },
        )
        self.runtime = ExtractorRuntime(
            order=0,
            output_format=NativeOutputFormat.INDEXED_JSONL,
            descriptor=descriptor,
            capabilities=(
                CapabilityCoverage(
                    capability=FactCapability.SOURCES,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Every included Python source is identified and hashed.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.SYMBOLS,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Classes, abstract classes, functions, and values are extracted.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.CALLABLES,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Functions, methods, constructors, and lambdas are extracted.",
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
                    status=CapabilityStatus.PARTIAL,
                    explanation=(
                        "Ordered bindings, positional-only and keyword-only kinds, authored defaults, and independent "
                        "optionality are preserved; unsupported callable-list syntax retains explicit evidence."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.TYPE_REFERENCES,
                    status=descriptor.type_reference_status(),
                    explanation=(
                        "Native annotations preserve named arguments, unions, tuples, nullable and callable forms; "
                        "unsupported children retain local evidence."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.ANNOTATIONS,
                    status=CapabilityStatus.PARTIAL,
                    explanation=(
                        "Class and callable decorators and declared type annotations are extracted; "
                        "arbitrary annotations are not evaluated."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.MODIFIERS,
                    status=CapabilityStatus.PARTIAL,
                    explanation=(
                        "Language-default visibility and independent naming conventions are separate; proven Final and "
                        "final annotations retain modifiers."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.ATTRIBUTES,
                    status=CapabilityStatus.SUPPORTED,
                    explanation=(
                        "Class property identity, exact declared type, visibility, optionality, and member kind "
                        "are extracted."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.ASSIGNED_VALUES,
                    status=CapabilityStatus.SUPPORTED,
                    explanation=(
                        "Ordered assignment evidence distinguishes calls, references, literals, unresolved "
                        "expressions, and declarations without an assigned value."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.INHERITANCE,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Every declared Python base expression is recorded.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.NAMESPACES,
                    status=CapabilityStatus.UNSUPPORTED,
                    explanation="Python namespace declarations are not extracted yet.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.DECLARATION_KINDS,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Classes and abstract classes publish exact shared declaration kinds.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.COMPOSITION,
                    status=CapabilityStatus.UNSUPPORTED,
                    explanation=(
                        "Python base expressions are reported as inheritance; no distinct composition relation "
                        "syntax is classified."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.DEPENDENCIES,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Imports are normalized and resolved when targets are present.",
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
                        "Authored base expressions are preserved without interpreting runtime rebinding, "
                        "metaclasses, or framework conventions."
                    ),
                    inventory=CapabilityStatus.SUPPORTED,
                    inventory_explanation=(
                        "Every authored class base expression in included Python sources is emitted deterministically."
                    ),
                ),
                RelationshipCoverage(
                    family=RelationshipFamily.MEMBER,
                    evidence_requirements=RelationshipFamily.MEMBER.evidence_requirements,
                    semantics=CapabilityStatus.PARTIAL,
                    semantics_explanation=(
                        "Declared member and callable types, static calls, and assigned values are preserved "
                        "without resolving dynamic types or runtime mutation."
                    ),
                    inventory=CapabilityStatus.PARTIAL,
                    inventory_explanation=(
                        "Members with exact source owners are emitted deterministically; "
                        "unresolved property receivers retain local inventory limitations."
                    ),
                ),
                RelationshipCoverage(
                    family=RelationshipFamily.DEPENDENCY,
                    evidence_requirements=RelationshipFamily.DEPENDENCY.evidence_requirements,
                    semantics=CapabilityStatus.SUPPORTED,
                    semantics_explanation=(
                        "Authored import dependencies are normalized with explicit resolved, external, or "
                        "unresolved state; dynamic loading is excluded."
                    ),
                    inventory=CapabilityStatus.SUPPORTED,
                    inventory_explanation=(
                        "Every authored import declaration in included Python sources is emitted deterministically."
                    ),
                ),
            ),
            file_extensions=(".py",),
            command=(sys.executable,),
            version_arguments=("--version",),
            entrypoint=ModuleExtractorEntrypoint(
                package="modwire.extraction.extractors.resources",
                path="python/script.py",
                module="modwire.extraction.extractors.resources.python.script",
            ),
        )

        self.batch_config = BatchConfig(
            size=500,
            parallel_threshold=500,
            parallel_size=1000,
            max_workers=4,
            planner=BatchPlannerKind.BALANCED,
        )

    def import_identities(self, files: dict[FileId, SourceFile]) -> dict[FileId, tuple[ImportIdentity, ...]]:
        return self.identities.import_identities(files)
