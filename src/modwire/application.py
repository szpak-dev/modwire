from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Self

from wireup import create_sync_container

import modwire

from .architecture.boundaries.models.architecture_error import ArchitectureError
from .architecture.boundaries.models.unknown_flow_analyzer_error import UnknownFlowAnalyzerError
from .architecture.config.models.architecture_config import ArchitectureConfig
from .architecture.config.models.architecture_config_error import ArchitectureConfigError
from .architecture.config.models.architecture_config_validation_error import ArchitectureConfigValidationError
from .architecture.config.models.architecture_config_violation import ArchitectureConfigViolation
from .architecture.facade import ArchitectureFacade
from .architecture.report.models.report_catalog import ReportCatalog
from .architecture.report.models.report_node import ReportNode
from .architecture.shape.models.architecture_shape_error import ArchitectureShapeError
from .architecture.shape.models.architecture_shape_validation_error import ArchitectureShapeValidationError
from .architecture.shape.models.architecture_shape_violation import ArchitectureShapeViolation
from .architecture.shape.models.shape_rule_kind import ShapeRuleKind
from .architecture.shape.models.shape_symbol_kind import ShapeSymbolKind
from .cli.cache.models.cache_access_error import CacheAccessError
from .cli.cache.models.cache_error import CacheError
from .cli.cache.models.cache_options import CacheOptions
from .cli.cache.models.cache_outcome import CacheOutcome
from .cli.cache.models.cache_ownership_error import CacheOwnershipError
from .cli.cache.models.cache_stage import CacheStage
from .cli.cache.models.cache_validation_error import CacheValidationError
from .cli.cache.models.cache_violation import CacheViolation
from .cli.cache.models.cached_result import CachedResult
from .cli.facade import CliFacade
from .cli.initialization.models.initialization_error import InitializationError
from .cli.initialization.models.invalid_initialization_target_error import InvalidInitializationTargetError
from .cli.pipeline.models.configuration_load_error import ConfigurationLoadError
from .cli.pipeline.models.extractor_contract_error import ExtractorContractError
from .cli.pipeline.models.extractor_contract_violation import ExtractorContractViolation
from .cli.pipeline.models.extractor_execution_error import ExtractorExecutionError
from .cli.pipeline.models.extractor_resource_error import ExtractorResourceError
from .cli.pipeline.models.extractor_unavailable_error import ExtractorUnavailableError
from .cli.pipeline.models.file_entry import FileEntry
from .cli.pipeline.models.file_observation import FileObservation
from .cli.pipeline.models.file_observation_identity import FileObservationIdentity
from .cli.pipeline.models.invalid_source_root_error import InvalidSourceRootError
from .cli.pipeline.models.pipeline_error import PipelineError
from .cli.pipeline.models.pipeline_validation_error import PipelineValidationError
from .cli.pipeline.models.pipeline_violation import PipelineViolation
from .cli.pipeline.models.source_access_error import SourceAccessError
from .cli.pipeline.models.source_observation import SourceObservation
from .cli.pipeline.models.source_observation_invalidated_error import SourceObservationInvalidatedError
from .extraction.extractors.models.batch_planner_kind import BatchPlannerKind
from .extraction.extractors.models.duplicate_identity_error import DuplicateIdentityError
from .extraction.extractors.models.extraction_error import ExtractionError
from .extraction.extractors.models.extractor_error import ExtractorError
from .extraction.extractors.models.extractor_invariant_error import ExtractorInvariantError
from .extraction.extractors.models.extractor_invariant_violation import ExtractorInvariantViolation
from .extraction.extractors.models.source_parse_error import SourceParseError
from .extraction.extractors.models.unsupported_language_error import UnsupportedLanguageError
from .extraction.extractors.models.unsupported_parser_error import UnsupportedParserError
from .extraction.facade import ExtractionFacade
from .implementation.facade import ImplementationFacade
from .implementation.manifest.models.implementation_manifest import ImplementationManifest
from .implementation.manifest.models.implementation_manifest_document import ImplementationManifestDocument
from .implementation.manifest.models.implementation_manifest_error import ImplementationManifestError
from .implementation.manifest.models.implementation_manifest_validation_error import (
    ImplementationManifestValidationError,
)
from .implementation.manifest.models.implementation_manifest_violation import ImplementationManifestViolation
from .implementation.manifest.models.invalid_implementation_manifest_error import InvalidImplementationManifestError
from .implementation.manifest.models.manifest_annotation import ManifestAnnotation
from .implementation.manifest.models.manifest_annotation_role import ManifestAnnotationRole
from .implementation.manifest.models.manifest_attribute import ManifestAttribute
from .implementation.manifest.models.manifest_callable import ManifestCallable
from .implementation.manifest.models.manifest_declaration_relation import ManifestDeclarationRelation
from .implementation.manifest.models.manifest_dependency import ManifestDependency
from .implementation.manifest.models.manifest_dependency_target_kind import ManifestDependencyTargetKind
from .implementation.manifest.models.manifest_format import ManifestFormat
from .implementation.manifest.models.manifest_namespace import ManifestNamespace
from .implementation.manifest.models.manifest_parameter import ManifestParameter
from .implementation.manifest.models.manifest_signature import ManifestSignature
from .implementation.manifest.models.manifest_span import ManifestSpan
from .implementation.manifest.models.manifest_symbol import ManifestSymbol
from .implementation.manifest.models.unsupported_manifest_format_error import UnsupportedManifestFormatError
from .shared.code.models.callables.source_anonymous_callable import SourceAnonymousCallable
from .shared.code.models.callables.source_anonymous_parameter_binding import SourceAnonymousParameterBinding
from .shared.code.models.callables.source_authored_parameter_default import SourceAuthoredParameterDefault
from .shared.code.models.callables.source_call import SourceCall
from .shared.code.models.callables.source_call_resolution import SourceCallResolution
from .shared.code.models.callables.source_callable import SourceCallable
from .shared.code.models.callables.source_callable_alias import SourceCallableAlias
from .shared.code.models.callables.source_callable_kind import SourceCallableKind
from .shared.code.models.callables.source_callable_role import SourceCallableRole
from .shared.code.models.callables.source_callable_value import SourceCallableValue
from .shared.code.models.callables.source_class_method import SourceClassMethod
from .shared.code.models.callables.source_default_kind import SourceDefaultKind
from .shared.code.models.callables.source_function import SourceFunction
from .shared.code.models.callables.source_named_parameter_binding import SourceNamedParameterBinding
from .shared.code.models.callables.source_no_parameter_default import SourceNoParameterDefault
from .shared.code.models.callables.source_overload_group_identity import SourceOverloadGroupIdentity
from .shared.code.models.callables.source_overload_membership_kind import SourceOverloadMembershipKind
from .shared.code.models.callables.source_parameter import SourceParameter
from .shared.code.models.callables.source_parameter_binding_kind import SourceParameterBindingKind
from .shared.code.models.callables.source_parameter_kind import SourceParameterKind
from .shared.code.models.callables.source_parameter_metadata import SourceParameterMetadata
from .shared.code.models.callables.source_pattern_parameter_binding import SourcePatternParameterBinding
from .shared.code.models.callables.source_signature import SourceSignature
from .shared.code.models.callables.source_signature_kind import SourceSignatureKind
from .shared.code.models.callables.source_standalone_callable import SourceStandaloneCallable
from .shared.code.models.callables.source_unresolved_method import SourceUnresolvedMethod
from .shared.code.models.callables.source_unsupported_parameter import SourceUnsupportedParameter
from .shared.code.models.callables.source_unsupported_parameter_metadata import SourceUnsupportedParameterMetadata
from .shared.code.models.capabilities.capability_coverage import CapabilityCoverage
from .shared.code.models.capabilities.capability_status import CapabilityStatus
from .shared.code.models.capabilities.fact_capability import FactCapability
from .shared.code.models.capabilities.relationship_coverage import RelationshipCoverage
from .shared.code.models.capabilities.relationship_family import RelationshipFamily
from .shared.code.models.declarations.declaration_family import DeclarationFamily
from .shared.code.models.declarations.declaration_identity import DeclarationIdentity
from .shared.code.models.declarations.source_alias_declaration_payload import SourceAliasDeclarationPayload
from .shared.code.models.declarations.source_binding_kind import SourceBindingKind
from .shared.code.models.declarations.source_block_scope import SourceBlockScope
from .shared.code.models.declarations.source_conventional_visibility import SourceConventionalVisibility
from .shared.code.models.declarations.source_declaration import SourceDeclaration
from .shared.code.models.declarations.source_declaration_payload_kind import SourceDeclarationPayloadKind
from .shared.code.models.declarations.source_declaration_relation import SourceDeclarationRelation
from .shared.code.models.declarations.source_declaration_relation_kind import SourceDeclarationRelationKind
from .shared.code.models.declarations.source_declaration_scope import SourceDeclarationScope
from .shared.code.models.declarations.source_file_scope import SourceFileScope
from .shared.code.models.declarations.source_member_relation import SourceMemberRelation
from .shared.code.models.declarations.source_member_relation_kind import SourceMemberRelationKind
from .shared.code.models.declarations.source_modifier_kind import SourceModifierKind
from .shared.code.models.declarations.source_namespace import SourceNamespace
from .shared.code.models.declarations.source_namespace_kind import SourceNamespaceKind
from .shared.code.models.declarations.source_namespace_membership import SourceNamespaceMembership
from .shared.code.models.declarations.source_namespace_membership_kind import SourceNamespaceMembershipKind
from .shared.code.models.declarations.source_no_namespace import SourceNoNamespace
from .shared.code.models.declarations.source_no_visibility_convention import SourceNoVisibilityConvention
from .shared.code.models.declarations.source_object_alias_declaration_payload import SourceObjectAliasDeclarationPayload
from .shared.code.models.declarations.source_ordinary_declaration_payload import SourceOrdinaryDeclarationPayload
from .shared.code.models.declarations.source_placement import SourcePlacement
from .shared.code.models.declarations.source_property_candidate_relation import SourcePropertyCandidateRelation
from .shared.code.models.declarations.source_resolved_target import SourceResolvedTarget
from .shared.code.models.declarations.source_scope_kind import SourceScopeKind
from .shared.code.models.declarations.source_signature_alias_declaration_payload import (
    SourceSignatureAliasDeclarationPayload,
)
from .shared.code.models.declarations.source_symbol import SourceSymbol
from .shared.code.models.declarations.source_symbol_kind import SourceSymbolKind
from .shared.code.models.declarations.source_unresolved_reason import SourceUnresolvedReason
from .shared.code.models.declarations.source_unresolved_target import SourceUnresolvedTarget
from .shared.code.models.declarations.source_visibility import SourceVisibility
from .shared.code.models.declarations.source_visibility_convention_kind import SourceVisibilityConventionKind
from .shared.code.models.declarations.source_visibility_origin import SourceVisibilityOrigin
from .shared.code.models.dependencies.dependency_graph import DependencyGraph
from .shared.code.models.dependencies.edge import Edge
from .shared.code.models.dependencies.node import Node
from .shared.code.models.dependencies.node_kind import NodeKind
from .shared.code.models.dependencies.source_dependency_kind import SourceDependencyKind
from .shared.code.models.dependencies.source_dependency_resolution import SourceDependencyResolution
from .shared.code.models.failures.code_error import CodeError
from .shared.code.models.failures.code_validation_error import CodeValidationError
from .shared.code.models.failures.code_violation import CodeViolation
from .shared.code.models.inventories.file_inventory_coverage import FileInventoryCoverage
from .shared.code.models.inventories.inventory_coverage import InventoryCoverage
from .shared.code.models.inventories.inventory_limitation import InventoryLimitation
from .shared.code.models.inventories.inventory_limitation_kind import InventoryLimitationKind
from .shared.code.models.inventories.inventory_location_kind import InventoryLocationKind
from .shared.code.models.inventories.inventory_scope_location import InventoryScopeLocation
from .shared.code.models.inventories.inventory_source_location import InventorySourceLocation
from .shared.code.models.inventories.inventory_status import InventoryStatus
from .shared.code.models.inventories.member_inventory_coverage import MemberInventoryCoverage
from .shared.code.models.maps.code_map import CodeMap
from .shared.code.models.maps.code_map_producer import CodeMapProducer
from .shared.code.models.maps.extractor_descriptor import ExtractorDescriptor
from .shared.code.models.maps.queryable_code_map import QueryableCodeMap
from .shared.code.models.queries.dependency_edge_result import DependencyEdgeResult
from .shared.code.models.queries.dependency_node_result import DependencyNodeResult
from .shared.code.models.queries.query_builder import QueryBuilder
from .shared.code.models.queries.source_file_result import SourceFileResult
from .shared.code.models.queries.source_item_result import SourceItemResult
from .shared.code.models.source_types.callable_form import SourceCallableTypeForm
from .shared.code.models.source_types.callable_parameter_mode import SourceCallableTypeParameterMode
from .shared.code.models.source_types.composite_form import SourceCompositeTypeForm
from .shared.code.models.source_types.enum_member_form import SourceEnumMemberTypeForm
from .shared.code.models.source_types.imported_member_form import SourceImportedMemberTypeForm
from .shared.code.models.source_types.kind import SourceTypeKind
from .shared.code.models.source_types.limitation import SourceTypeLimitation
from .shared.code.models.source_types.limitation_kind import SourceTypeLimitationKind
from .shared.code.models.source_types.named_form import SourceNamedTypeForm
from .shared.code.models.source_types.node import SourceTypeNode
from .shared.code.models.source_types.observation import SourceTypeObservation
from .shared.code.models.source_types.observed_type_syntax import SourceObservedTypeSyntax
from .shared.code.models.source_types.payload_location_kind import SourcePayloadLocationKind
from .shared.code.models.source_types.state_form import SourceTypeStateForm
from .shared.code.models.source_types.syntax_kind import SourceTypeSyntaxKind
from .shared.code.models.source_types.tuple_element_mode import SourceTupleElementMode
from .shared.code.models.source_types.tuple_form import SourceTupleTypeForm
from .shared.code.models.source_types.type_parameter import SourceTypeParameter
from .shared.code.models.source_types.type_parameter_bound_kind import SourceTypeParameterBoundKind
from .shared.code.models.source_types.type_parameter_kind import SourceTypeParameterKind
from .shared.code.models.source_types.type_parameter_variance import SourceTypeParameterVariance
from .shared.code.models.source_types.unavailable_type_syntax import SourceUnavailableTypeSyntax
from .shared.code.models.source_types.whole_payload_slot_location import SourceWholePayloadSlotLocation
from .shared.code.models.source_types.wildcard_bound_kind import SourceWildcardBoundKind
from .shared.code.models.source_types.wildcard_form import SourceWildcardTypeForm
from .shared.code.models.sources.digest_algorithm import DigestAlgorithm
from .shared.code.models.sources.file_id import FileId
from .shared.code.models.sources.import_crossing_type import ImportCrossingType
from .shared.code.models.sources.import_identity import ImportIdentity
from .shared.code.models.sources.import_specifier import ImportSpecifier
from .shared.code.models.sources.runtime_observation import RuntimeObservation
from .shared.code.models.sources.scan_policy import ScanPolicy
from .shared.code.models.sources.source_artifact import SourceArtifact
from .shared.code.models.sources.source_export import SourceExport
from .shared.code.models.sources.source_export_kind import SourceExportKind
from .shared.code.models.sources.source_extraction import SourceExtraction
from .shared.code.models.sources.source_file import SourceFile
from .shared.code.models.sources.source_import import SourceImport
from .shared.code.models.sources.source_imported_symbol import SourceImportedSymbol
from .shared.code.models.sources.source_manifest import SourceManifest
from .shared.code.models.sources.source_manifest_identity import SourceManifestIdentity
from .shared.code.models.sources.source_resolved_export_binding import SourceResolvedExportBinding
from .shared.code.models.values.source_assigned_value import SourceAssignedValue
from .shared.code.models.values.source_assigned_value_kind import SourceAssignedValueKind
from .shared.code.models.values.source_class_property import SourceClassProperty
from .shared.code.models.values.source_enum_member_property_payload import SourceEnumMemberPropertyPayload
from .shared.code.models.values.source_member_kind import SourceMemberKind
from .shared.code.models.values.source_ordinary_property_payload import SourceOrdinaryPropertyPayload
from .shared.code.models.values.source_property_origin import SourcePropertyOrigin
from .shared.code.models.values.source_property_origin_kind import SourcePropertyOriginKind
from .shared.code.models.values.source_property_payload_kind import SourcePropertyPayloadKind
from .shared.code.models.values.source_value import SourceValue
from .shared.code.models.values.source_value_declaration_kind import SourceValueDeclarationKind
from .shared.code.models.values.source_value_scope import SourceValueScope
from .shared.failures.models.modwire_error import ModwireError
from .shared.failures.models.modwire_error_code import ModwireErrorCode

__all__ = [
    "SourceAnonymousParameterBinding",
    "SourceAuthoredParameterDefault",
    "SourceCallableAlias",
    "SourceCallableRole",
    "SourceDefaultKind",
    "SourceNamedParameterBinding",
    "SourceNoParameterDefault",
    "SourceOverloadGroupIdentity",
    "SourceOverloadMembershipKind",
    "SourceParameterBindingKind",
    "SourceParameterMetadata",
    "SourcePatternParameterBinding",
    "SourceStandaloneCallable",
    "SourceUnsupportedParameter",
    "SourceUnsupportedParameterMetadata",
    "SourceAliasDeclarationPayload",
    "SourceConventionalVisibility",
    "SourceDeclarationPayloadKind",
    "SourceMemberRelation",
    "SourceMemberRelationKind",
    "SourcePropertyCandidateRelation",
    "SourceModifierKind",
    "SourceNoVisibilityConvention",
    "SourceObjectAliasDeclarationPayload",
    "SourceOrdinaryDeclarationPayload",
    "SourceSignatureAliasDeclarationPayload",
    "SourceSymbol",
    "SourceVisibilityConventionKind",
    "SourceVisibilityOrigin",
    "SourceCallableTypeForm",
    "SourceCallableTypeParameterMode",
    "SourceCompositeTypeForm",
    "SourceTypeLimitation",
    "SourceTypeLimitationKind",
    "SourceEnumMemberTypeForm",
    "SourceImportedMemberTypeForm",
    "SourceNamedTypeForm",
    "SourceTypeNode",
    "SourceTypeObservation",
    "SourceObservedTypeSyntax",
    "SourcePayloadLocationKind",
    "SourceTypeStateForm",
    "SourceTypeSyntaxKind",
    "SourceTypeParameter",
    "SourceTypeParameterBoundKind",
    "SourceTypeParameterKind",
    "SourceTypeParameterVariance",
    "SourceUnavailableTypeSyntax",
    "SourceWholePayloadSlotLocation",
    "SourceWildcardBoundKind",
    "SourceWildcardTypeForm",
    "SourcePropertyOrigin",
    "SourcePropertyOriginKind",
    "ManifestSignature",
    "ShapeRuleKind",
    "ShapeSymbolKind",
    "BatchPlannerKind",
    "ModwireErrorCode",
    "FileInventoryCoverage",
    "InventoryCoverage",
    "InventoryLimitation",
    "InventoryLimitationKind",
    "InventoryLocationKind",
    "InventoryScopeLocation",
    "InventorySourceLocation",
    "InventoryStatus",
    "MemberInventoryCoverage",
    "SourceBindingKind",
    "SourceBlockScope",
    "SourceDeclarationScope",
    "SourceFileScope",
    "SourceNamespaceMembership",
    "SourceNamespaceMembershipKind",
    "SourceNoNamespace",
    "SourcePlacement",
    "SourceResolvedExportBinding",
    "SourceResolvedTarget",
    "SourceScopeKind",
    "SourceUnresolvedMethod",
    "SourceUnresolvedReason",
    "SourceUnresolvedTarget",
    "ArchitectureConfigError",
    "ArchitectureConfigValidationError",
    "ArchitectureConfigViolation",
    "ArchitectureError",
    "ArchitectureShapeError",
    "ArchitectureShapeValidationError",
    "ArchitectureShapeViolation",
    "CacheAccessError",
    "CacheError",
    "CacheOptions",
    "CacheOutcome",
    "CacheOwnershipError",
    "CacheStage",
    "CacheValidationError",
    "CacheViolation",
    "CachedResult",
    "CodeMap",
    "CodeError",
    "CodeValidationError",
    "CodeViolation",
    "ConfigurationLoadError",
    "CapabilityCoverage",
    "CapabilityStatus",
    "DeclarationFamily",
    "DeclarationIdentity",
    "DigestAlgorithm",
    "DuplicateIdentityError",
    "ExtractionError",
    "ExtractorContractError",
    "ExtractorContractViolation",
    "ExtractorError",
    "ExtractorInvariantError",
    "ExtractorInvariantViolation",
    "ExtractorExecutionError",
    "ExtractorResourceError",
    "ExtractorUnavailableError",
    "FactCapability",
    "FileEntry",
    "FileObservation",
    "FileObservationIdentity",
    "ImplementationManifest",
    "ImplementationManifestDocument",
    "ImplementationManifestError",
    "ImplementationManifestValidationError",
    "ImplementationManifestViolation",
    "InitializationError",
    "InvalidImplementationManifestError",
    "InvalidInitializationTargetError",
    "InvalidSourceRootError",
    "ManifestFormat",
    "ManifestAnnotation",
    "ManifestAnnotationRole",
    "ManifestAttribute",
    "ManifestCallable",
    "ManifestDeclarationRelation",
    "ManifestDependency",
    "ManifestDependencyTargetKind",
    "ManifestNamespace",
    "ManifestParameter",
    "ManifestSpan",
    "ManifestSymbol",
    "ModwireError",
    "ModwireApplication",
    "PipelineError",
    "PipelineValidationError",
    "PipelineViolation",
    "QueryableCodeMap",
    "RelationshipCoverage",
    "RelationshipFamily",
    "ScanPolicy",
    "SourceAssignedValue",
    "SourceAssignedValueKind",
    "SourceCall",
    "SourceCallResolution",
    "SourceCallable",
    "SourceCallableKind",
    "SourceAccessError",
    "SourceMemberKind",
    "SourceManifestIdentity",
    "SourceObservation",
    "SourceObservationInvalidatedError",
    "SourceParseError",
    "SourceDeclarationRelationKind",
    "SourceDependencyKind",
    "SourceDependencyResolution",
    "SourceNamespaceKind",
    "SourceParameter",
    "SourceParameterKind",
    "SourceSymbolKind",
    "SourceTupleTypeForm",
    "SourceTupleElementMode",
    "SourcePropertyPayloadKind",
    "SourceOrdinaryPropertyPayload",
    "SourceEnumMemberPropertyPayload",
    "SourceTypeKind",
    "SourceVisibility",
    "CodeMapProducer",
    "DependencyEdgeResult",
    "DependencyGraph",
    "DependencyNodeResult",
    "Edge",
    "ExtractorDescriptor",
    "FileId",
    "ImportCrossingType",
    "ImportIdentity",
    "ImportSpecifier",
    "Node",
    "NodeKind",
    "QueryBuilder",
    "RuntimeObservation",
    "SourceAnonymousCallable",
    "SourceArtifact",
    "SourceCallableValue",
    "SourceClassMethod",
    "SourceClassProperty",
    "SourceDeclaration",
    "SourceDeclarationRelation",
    "SourceExport",
    "SourceExportKind",
    "SourceExtraction",
    "SourceFile",
    "SourceFileResult",
    "SourceFunction",
    "SourceImport",
    "SourceImportedSymbol",
    "SourceItemResult",
    "SourceManifest",
    "SourceNamespace",
    "SourceSignature",
    "SourceSignatureKind",
    "SourceValue",
    "SourceValueDeclarationKind",
    "SourceValueScope",
    "UnknownFlowAnalyzerError",
    "UnsupportedLanguageError",
    "UnsupportedManifestFormatError",
    "UnsupportedParserError",
]


@dataclass(frozen=True)
class ModwireApplication:
    """Public entry point for extraction, implementation manifests, architecture analysis, and the Modwire CLI."""

    architecture: ArchitectureFacade
    """Facade providing architecture configuration, analysis, and reports."""
    cli: CliFacade
    """Facade coordinating filesystem access, processes, and cache operations."""
    extraction: ExtractionFacade
    """Facade providing language registration and code-map extraction."""
    implementation: ImplementationFacade
    """Facade producing and reading implementation manifests."""

    @classmethod
    def create(cls) -> Self:
        """Create an isolated application with all services resolved through Wireup."""

        container = create_sync_container(injectables=[modwire])
        try:
            return cls(
                architecture=container.get(ArchitectureFacade),
                cli=container.get(CliFacade),
                extraction=container.get(ExtractionFacade),
                implementation=container.get(ImplementationFacade),
            )
        finally:
            container.close()

    def configure(self, values: Mapping[str, object]) -> ArchitectureConfig:
        """Validate architecture configuration values."""

        return self.architecture.configure(values)

    def supported_languages(self) -> tuple[str, ...]:
        """Return source languages with registered extractors in canonical order."""

        return self.extraction.supported_languages()

    def catalog(self) -> ReportCatalog:
        """Return the available architecture reports."""

        return self.architecture.catalog()

    def analyze(self, code_map: QueryableCodeMap, config: ArchitectureConfig) -> tuple[ReportNode, ...]:
        """Analyze a code map with a validated architecture configuration."""

        return self.architecture.analyze(code_map, config)

    def analyze_cached(
        self, code_map: QueryableCodeMap, config: ArchitectureConfig, options: CacheOptions
    ) -> tuple[ReportNode, ...]:
        """Analyze a code map, reusing reports for an exact map and configuration identity."""

        return self.analyze_cached_with_diagnostics(code_map, config, options).value

    def analyze_cached_with_diagnostics(
        self, code_map: QueryableCodeMap, config: ArchitectureConfig, options: CacheOptions
    ) -> CachedResult[tuple[ReportNode, ...]]:
        """Analyze a code map and report the public outcome of report-cache reuse."""

        cached = self.cli.cached_reports(code_map.code_map, config, options)
        if cached.value is not None:
            self.cli.maintain_cache(options)
            return CachedResult(value=cached.value, outcomes=cached.outcomes)
        reports = self.architecture.analyze(code_map, config)
        self.cli.store_reports(code_map.code_map, config, reports, options)
        self.cli.maintain_cache(options)
        outcome = cached.outcome(CacheStage.REPORTS).model_copy(update={"computed": 1, "stored": 1})
        return CachedResult(value=reports, outcomes=(outcome,))

    def discover(self, root: str, policy: ScanPolicy) -> tuple[str, ...]:
        """Discover supported source languages beneath a root using the caller's scan policy."""

        return tuple(
            language
            for language in self.supported_languages()
            if self.cli.has_source_files(self.extraction.request(language, str(root)), policy)
        )

    def generate_map(self, language: str, root: str, policy: ScanPolicy) -> CodeMap:
        """Extract one language and return its code map with honest scan metrics.

        ``files_excluded`` counts only source files encountered and excluded directly.
        ``directories_pruned`` counts directories rejected before descent; their
        descendants are deliberately unobserved and are not included in file counts.
        """

        request = self.extraction.request(language, str(root))
        return self.extraction.generate_map(request, self.cli.extract(request, policy))

    def generate_queryable_map(self, language: str, root: str, policy: ScanPolicy) -> QueryableCodeMap:
        """Extract source files and return a queryable code map."""

        return QueryableCodeMap.model_construct(code_map=self.generate_map(language, root, policy))

    def generate_map_cached(self, language: str, root: str, policy: ScanPolicy, options: CacheOptions) -> CodeMap:
        """Return a code map with content-addressed source and complete-source-set reuse."""

        return self.generate_map_cached_with_diagnostics(language, root, policy, options).value

    def generate_map_cached_with_diagnostics(
        self, language: str, root: str, policy: ScanPolicy, options: CacheOptions
    ) -> CachedResult[CodeMap]:
        """Return a code map and public outcomes for extraction and complete-map reuse."""

        observation = self.observe_sources(language, root, policy)
        cached = self.generate_map_cached_from_observation_with_diagnostics(observation, options)
        outcomes = tuple(outcome.model_copy(update={"source_observation_reused": False}) for outcome in cached.outcomes)
        return CachedResult[CodeMap].model_construct(value=cached.value, outcomes=outcomes).validate_outcomes()

    def generate_map_cached_from_observation_with_diagnostics(
        self, observation: SourceObservation, options: CacheOptions
    ) -> CachedResult[CodeMap]:
        """Return a cached code map derived from the exact supplied source observation."""

        request = observation.request
        self.cli.validate_observation(observation)
        plan = self.cli.prepare_cache(observation)
        cached = self.cli.cached_code_map(plan, options)
        outcome = cached.outcome(CacheStage.CODE_MAP)
        if cached.value is not None:
            code_map = cached.value
            extraction_outcomes = (
                CacheOutcome(
                    stage=CacheStage.EXTRACTION,
                    namespace=options.namespace,
                    hits=len(plan.sources),
                ),
            )
        else:
            sources = self.cli.cached_sources(plan, options)
            self.cli.maintain_source_set(plan, options)
            code_map = self.extraction.generate_map(request, sources.value)
            self.cli.store_code_map(plan, code_map, options)
            outcome = outcome.model_copy(update={"computed": 1, "stored": 1})
            extraction_outcomes = sources.outcomes
        self.cli.maintain_cache(options)
        outcomes = tuple(
            cache_outcome.model_copy(update={"source_observation_reused": True})
            for cache_outcome in (*extraction_outcomes, outcome)
        )
        return CachedResult[CodeMap].model_construct(value=code_map, outcomes=outcomes).validate_outcomes()

    def generate_queryable_map_cached(
        self, language: str, root: str, policy: ScanPolicy, options: CacheOptions
    ) -> QueryableCodeMap:
        """Return a queryable code map with content-addressed persistent reuse."""

        return self.generate_queryable_map_cached_with_diagnostics(language, root, policy, options).value

    def generate_queryable_map_cached_with_diagnostics(
        self, language: str, root: str, policy: ScanPolicy, options: CacheOptions
    ) -> CachedResult[QueryableCodeMap]:
        """Return a queryable code map and public outcomes for every applicable cache stage."""

        cached = self.generate_map_cached_with_diagnostics(language, root, policy, options)
        return (
            CachedResult[QueryableCodeMap]
            .model_construct(value=QueryableCodeMap.model_construct(code_map=cached.value), outcomes=cached.outcomes)
            .validate_outcomes()
        )

    def generate_queryable_map_cached_from_observation_with_diagnostics(
        self, observation: SourceObservation, options: CacheOptions
    ) -> CachedResult[QueryableCodeMap]:
        """Return a queryable cached map derived from the exact supplied source observation."""

        cached = self.generate_map_cached_from_observation_with_diagnostics(observation, options)
        return (
            CachedResult[QueryableCodeMap]
            .model_construct(value=QueryableCodeMap.model_construct(code_map=cached.value), outcomes=cached.outcomes)
            .validate_outcomes()
        )

    def observe_sources(self, language: str, root: str, policy: ScanPolicy) -> SourceObservation:
        """Observe one complete immutable canonical source inventory without parsing source."""

        request = self.extraction.request(language, str(root))
        return self.cli.observe(request, policy)

    def observe_files(self, root: str, policy: ScanPolicy) -> FileObservation:
        """Observe included regular files and their content identities without selecting or parsing a language.

        Completeness is relative to the effective scan policy. Excluded and pruned
        paths remain unobserved. Invalid roots and filesystem failures raise typed
        errors rather than returning a partial inventory. Capture spans a traversal
        interval and does not provide an atomic filesystem snapshot.
        """

        return self.cli.observe_files(root, policy)

    def source_manifest_identity(self, language: str, root: str, policy: ScanPolicy) -> SourceManifestIdentity:
        """Observe the current canonical source-manifest identity without parsing source."""

        return self.observe_sources(language, root, policy).identity()

    def implementation_manifest(self, code_map: CodeMap, format: ManifestFormat) -> ImplementationManifestDocument:
        """Publish a deterministic, provenance-bearing implementation manifest."""

        return self.implementation.manifest(code_map, format)

    def implementation_manifest_formats(self) -> tuple[ManifestFormat, ...]:
        """Return the implementation-manifest formats registered in this application."""

        return self.implementation.formats()

    def read_implementation_manifest(self, document: ImplementationManifestDocument) -> ImplementationManifest:
        """Read and canonically validate a serialized implementation manifest."""

        return self.implementation.read(document)

    def clear_cache(self, options: CacheOptions) -> None:
        """Clear only the Modwire-owned directory for one cache namespace."""

        self.cli.clear_cache(options)

    def load_configuration(self, dot_dir: str) -> ArchitectureConfig:
        """Load and validate an architecture configuration from a directory."""

        return self.cli.load_configuration(str(dot_dir))

    def initialize(self, root: str, dot_dir: str, force: bool) -> int:
        """Create project-local Modwire configuration and agent guidance."""

        return self.cli.initialize(str(root), str(dot_dir), force)

    def run_extractor(self, language: str) -> int:
        """Run the native extractor transport for one supported language."""

        return self.cli.run_extractor(language)

    def run(self, argv: Sequence[str]) -> int:
        """Run the Modwire command line interface and return its process status."""

        return self.cli.run(argv)
