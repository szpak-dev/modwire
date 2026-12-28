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
from ..models.entrypoints.file_entrypoint import FileExtractorEntrypoint
from ..models.extractor_runtime import ExtractorRuntime
from ..models.native_output_format import NativeOutputFormat


@injectable(as_type=SourceExtractor, qualifier="ruby")
class RubyExtractor(SourceExtractor):
    runtime: ExtractorRuntime
    batch_config: BatchConfig

    def __init__(self) -> None:
        descriptor = ExtractorDescriptor(
            id="modwire.ruby.prism",
            version="8",
            language="ruby",
            runtime="ruby",
            type_forms={
                SourceTypeKind.NAMED: CapabilityStatus.PARTIAL,
                SourceTypeKind.NO_RESULT: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.ENUM_MEMBER: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.IMPORTED_MEMBER: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.UNION: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.INTERSECTION: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.ARRAY: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.TUPLE: CapabilityStatus.UNSUPPORTED,
                SourceTypeKind.NULLABLE: CapabilityStatus.UNSUPPORTED,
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
            order=4,
            output_format=NativeOutputFormat.INDEXED_JSONL,
            descriptor=descriptor,
            capabilities=(
                CapabilityCoverage(
                    capability=FactCapability.SOURCES,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Every included Ruby source is identified and hashed.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.SYMBOLS,
                    status=CapabilityStatus.PARTIAL,
                    explanation="Classes, modules, and statically named constants are extracted.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.CALLABLES,
                    status=CapabilityStatus.PARTIAL,
                    explanation=(
                        "Instance methods, singleton methods, and constructors owned by statically named classes "
                        "or modules are extracted; aliases and generated methods are not."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.CALLS,
                    status=CapabilityStatus.PARTIAL,
                    explanation=(
                        "Calls owned by extracted methods are emitted; dynamic dispatch and runtime-generated "
                        "targets remain unresolved."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.PARAMETERS,
                    status=CapabilityStatus.PARTIAL,
                    explanation=(
                        "Ordered bindings, authored defaults, keywords, rest, blocks, and forwarding are preserved "
                        "with explicit unsupported evidence."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.TYPE_REFERENCES,
                    status=descriptor.type_reference_status(),
                    explanation=(
                        "Callable types remain absent; authored constant relationship targets retain names and other "
                        "expressions retain unsupported evidence."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.ANNOTATIONS,
                    status=CapabilityStatus.UNSUPPORTED,
                    explanation="Ruby source annotations are not inferred.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.MODIFIERS,
                    status=CapabilityStatus.PARTIAL,
                    explanation=(
                        "Authored visibility directives are separate from language defaults; callable kinds remain "
                        "explicit."
                    ),
                ),
                CapabilityCoverage(
                    capability=FactCapability.ATTRIBUTES,
                    status=CapabilityStatus.PARTIAL,
                    explanation=(
                        "Instance writes and literal attribute declarations are preserved; "
                        "dynamic attribute names remain incomplete."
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
                    explanation="Authored class superclass clauses are recorded.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.NAMESPACES,
                    status=CapabilityStatus.PARTIAL,
                    explanation="Statically named module declarations are extracted as namespaces.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.DECLARATION_KINDS,
                    status=CapabilityStatus.SUPPORTED,
                    explanation="Ruby classes, modules, and constants publish exact shared declaration kinds.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.COMPOSITION,
                    status=CapabilityStatus.PARTIAL,
                    explanation="Literal include, prepend, and extend composition is recorded.",
                ),
                CapabilityCoverage(
                    capability=FactCapability.DEPENDENCIES,
                    status=CapabilityStatus.PARTIAL,
                    explanation=(
                        "Literal require and require_relative dependencies are normalized without load-path or "
                        "framework inference."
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
                        "Authored superclass and literal module-composition relations are preserved without "
                        "refinements, metaprogramming, or framework inference."
                    ),
                    inventory=CapabilityStatus.PARTIAL,
                    inventory_explanation=(
                        "Superclass, include, prepend, and extend sites are emitted, while dynamic composition "
                        "and reopened-definition merging are not available."
                    ),
                ),
                RelationshipCoverage(
                    family=RelationshipFamily.MEMBER,
                    evidence_requirements=RelationshipFamily.MEMBER.evidence_requirements,
                    semantics=CapabilityStatus.PARTIAL,
                    semantics_explanation=(
                        "Authored methods and bounded same-file call targets are preserved without runtime "
                        "dispatch or generated members."
                    ),
                    inventory=CapabilityStatus.PARTIAL,
                    inventory_explanation=(
                        "Declared methods, literal attributes and static calls are emitted; dynamic members, "
                        "aliases and assigned-value relationship evidence remain incomplete."
                    ),
                ),
                RelationshipCoverage(
                    family=RelationshipFamily.DEPENDENCY,
                    evidence_requirements=RelationshipFamily.DEPENDENCY.evidence_requirements,
                    semantics=CapabilityStatus.PARTIAL,
                    semantics_explanation=(
                        "Literal require and require_relative calls are normalized without Ruby load-path, "
                        "Rails, or Zeitwerk inference."
                    ),
                    inventory=CapabilityStatus.PARTIAL,
                    inventory_explanation=(
                        "Authored literal loads are emitted, but dynamic loads and framework-generated "
                        "dependencies are not available."
                    ),
                ),
            ),
            file_extensions=(".rb",),
            command=("ruby",),
            version_arguments=(
                "-e",
                (
                    'abort "Ruby 4.0.x is required." unless RUBY_VERSION.start_with?("4.0."); '
                    'require "prism"; '
                    'abort "Prism 1.9.x is required." unless Prism::VERSION.start_with?("1.9."); '
                    'print "ruby #{RUBY_VERSION}; prism #{Prism::VERSION}"'
                ),
            ),
            entrypoint=FileExtractorEntrypoint(
                package="modwire.extraction.extractors.resources",
                path="ruby/script.rb",
                arguments=(),
            ),
        )

        self.batch_config = BatchConfig(
            size=500,
            parallel_threshold=500,
            parallel_size=1000,
            max_workers=8,
            planner=BatchPlannerKind.BALANCED,
        )

    def import_identities(self, files: dict[FileId, SourceFile]) -> dict[FileId, tuple[ImportIdentity, ...]]:
        return {file_id: (source_file.import_identity,) for file_id, source_file in files.items()}
