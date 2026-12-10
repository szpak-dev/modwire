from dataclasses import dataclass

from wireup import injectable

from ....shared.code.models.callables.source_call import SourceCall
from ....shared.code.models.callables.source_callable_alias import SourceCallableAlias
from ....shared.code.models.callables.source_parameter import SourceParameter
from ....shared.code.models.callables.source_parameter_kind import SourceParameterKind
from ....shared.code.models.callables.source_parameter_metadata import SourceParameterMetadata
from ....shared.code.models.callables.source_unsupported_parameter import SourceUnsupportedParameter
from ....shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ....shared.code.models.declarations.source_conventional_visibility import SourceConventionalVisibility
from ....shared.code.models.declarations.source_declaration import SourceDeclaration
from ....shared.code.models.declarations.source_file_scope import SourceFileScope
from ....shared.code.models.declarations.source_member_relation import SourceMemberRelation
from ....shared.code.models.declarations.source_modifier_kind import SourceModifierKind
from ....shared.code.models.declarations.source_namespace_membership_kind import SourceNamespaceMembershipKind
from ....shared.code.models.declarations.source_no_visibility_convention import SourceNoVisibilityConvention
from ....shared.code.models.declarations.source_placement import SourcePlacement
from ....shared.code.models.declarations.source_property_candidate_relation import SourcePropertyCandidateRelation
from ....shared.code.models.declarations.source_resolved_target import SourceResolvedTarget
from ....shared.code.models.declarations.source_symbol_kind import SourceSymbolKind
from ....shared.code.models.declarations.source_unresolved_target import SourceUnresolvedTarget
from ....shared.code.models.declarations.source_visibility import SourceVisibility
from ....shared.code.models.declarations.source_visibility_origin import SourceVisibilityOrigin
from ....shared.code.models.dependencies.source_dependency_resolution import SourceDependencyResolution
from ....shared.code.models.maps.code_map import CodeMap
from ....shared.code.models.sources.source_file import SourceFile
from ..contracts.manifest_compiler import ManifestCompiler
from ..models.implementation_manifest import ImplementationManifest
from ..models.implementation_manifest_validation_error import ImplementationManifestValidationError
from ..models.implementation_manifest_violation import ImplementationManifestViolation
from ..models.manifest_annotation import ManifestAnnotation
from ..models.manifest_annotation_role import ManifestAnnotationRole
from ..models.manifest_attribute import ManifestAttribute
from ..models.manifest_callable import ManifestCallable
from ..models.manifest_declaration_relation import ManifestDeclarationRelation
from ..models.manifest_dependency import ManifestDependency
from ..models.manifest_dependency_target_kind import ManifestDependencyTargetKind
from ..models.manifest_fact_ordering import ManifestFactOrdering
from ..models.manifest_namespace import ManifestNamespace
from ..models.manifest_parameter import ManifestParameter
from ..models.manifest_signature import ManifestSignature
from ..models.manifest_span import ManifestSpan
from ..models.manifest_symbol import ManifestSymbol


@injectable(as_type=ManifestCompiler)
@dataclass(frozen=True)
class CodeMapManifestCompiler(ManifestCompiler):
    ordering: ManifestFactOrdering

    def symbol(
        self,
        declaration_id: DeclarationIdentity,
        placement: SourcePlacement,
        import_identity: str,
        kind: SourceSymbolKind,
        visibility: SourceVisibility,
        visibility_origin: SourceVisibilityOrigin,
        visibility_convention: SourceConventionalVisibility | SourceNoVisibilityConvention,
        modifiers: tuple[SourceModifierKind, ...],
    ) -> ManifestSymbol:
        return ManifestSymbol(
            id=declaration_id,
            qualified_name=declaration_id.qualified_name
            if placement.namespace.kind is SourceNamespaceMembershipKind.MEMBER
            else f"{import_identity}.{declaration_id.qualified_name}",
            kind=kind,
            visibility=visibility,
            visibility_origin=visibility_origin,
            visibility_convention=visibility_convention,
            modifiers=modifiers,
        )

    def parameters(
        self,
        owner_id: DeclarationIdentity,
        parameters: tuple[SourceParameter | SourceUnsupportedParameter, ...],
    ) -> tuple[ManifestParameter, ...]:
        result: list[ManifestParameter] = []
        for position, parameter in enumerate(parameters):
            metadata = (
                parameter
                if parameter.kind is SourceParameterKind.UNSUPPORTED
                else SourceParameterMetadata(
                    kind=parameter.kind,
                    binding=parameter.binding,
                    default=parameter.default,
                    is_optional=parameter.is_optional,
                    is_by_reference=parameter.is_by_reference,
                )
            )
            result.append(
                ManifestParameter(
                    id=f"{owner_id.canonical()}:parameter:{position}",
                    owner_id=owner_id,
                    position=position,
                    metadata=metadata,
                )
            )
        return tuple(result)

    def callable_owners(
        self, source: SourceFile
    ) -> dict[DeclarationIdentity, SourceFileScope | SourceResolvedTarget | SourceUnresolvedTarget]:
        owners: dict[DeclarationIdentity, SourceFileScope | SourceResolvedTarget | SourceUnresolvedTarget] = {}
        file_owner = SourceFileScope()
        for callable_ in (*source.functions, *source.callable_values, *source.anonymous_callables):
            owners[callable_.declaration_id] = file_owner
        for declaration in source.declarations:
            owner = SourceResolvedTarget(declaration_id=declaration.declaration_id)
            for method in (*declaration.methods, *declaration.abstract_methods):
                owners[method.declaration_id] = owner
        for unresolved_method in source.unresolved_methods:
            owners[unresolved_method.declaration_id] = unresolved_method.owner
        return owners

    def compile(self, code_map: CodeMap) -> ImplementationManifest:
        namespaces: set[ManifestNamespace] = set()
        symbols: list[ManifestSymbol] = []
        symbol_ids: set[str] = set()
        callables: list[ManifestCallable] = []
        parameters: list[ManifestParameter] = []
        signatures: list[ManifestSignature] = []
        callable_aliases: list[SourceCallableAlias] = []
        member_relations: list[SourceMemberRelation | SourcePropertyCandidateRelation] = []
        attributes: list[ManifestAttribute] = []
        annotations: list[ManifestAnnotation] = []
        source_calls: list[SourceCall] = []
        declaration_relations: list[ManifestDeclarationRelation] = []
        dependencies: list[ManifestDependency] = []
        dependency_set: set[ManifestDependency] = set()
        spans: list[ManifestSpan] = []

        for _, source_file in sorted(code_map.extraction.files.items(), key=lambda item: str(item[0])):
            callable_owners = self.callable_owners(source_file)
            import_identity = str(source_file.import_identity)
            namespaces.update(
                ManifestNamespace(kind=item.kind, qualified_name=item.qualified_name) for item in source_file.namespaces
            )
            for declaration in source_file.declarations:
                symbols.append(
                    self.symbol(
                        declaration.declaration_id,
                        declaration.placement,
                        import_identity,
                        declaration.kind,
                        declaration.visibility,
                        declaration.visibility_origin,
                        declaration.visibility_convention,
                        declaration.modifiers,
                    )
                )
                symbol_ids.add(declaration.declaration_id.canonical())
                attributes.extend(self.attributes(declaration))
                annotations.extend(self.declaration_annotations(declaration))
                for signature in declaration.signatures:
                    signatures.append(
                        ManifestSignature(
                            id=signature.declaration_id,
                            owner_id=signature.owner_declaration_id,
                            kind=signature.kind,
                        )
                    )
                    parameters.extend(self.parameters(signature.declaration_id, signature.parameters))
                    spans.append(
                        ManifestSpan(
                            target_id=signature.declaration_id.canonical(),
                            line_start=signature.line_start,
                            line_end=signature.line_end,
                        )
                    )
            for function in source_file.functions:
                symbols.append(
                    self.symbol(
                        function.declaration_id,
                        function.placement,
                        import_identity,
                        SourceSymbolKind.FUNCTION,
                        function.visibility,
                        function.visibility_origin,
                        function.visibility_convention,
                        function.modifiers,
                    )
                )
                symbol_ids.add(function.declaration_id.canonical())
            for value in source_file.values:
                symbols.append(
                    self.symbol(
                        value.declaration_id,
                        value.placement,
                        import_identity,
                        value.value_kind,
                        value.visibility,
                        value.visibility_origin,
                        value.visibility_convention,
                        value.modifiers,
                    )
                )
                symbol_ids.add(value.declaration_id.canonical())
            for callable_value in source_file.canonical_callables():
                callable_id = callable_value.declaration_id
                canonical_id = callable_id.canonical()
                if canonical_id not in symbol_ids:
                    symbols.append(
                        self.symbol(
                            callable_id,
                            callable_value.placement,
                            import_identity,
                            SourceSymbolKind.CALLABLE,
                            callable_value.visibility,
                            callable_value.visibility_origin,
                            callable_value.visibility_convention,
                            callable_value.modifiers,
                        )
                    )
                    symbol_ids.add(canonical_id)
                callables.append(
                    ManifestCallable(
                        symbol_id=callable_id,
                        callable_kind=callable_value.kind,
                        role=callable_value.role,
                        overload=callable_value.overload,
                        owner=callable_owners[callable_id],
                        placement=callable_value.placement,
                        name=callable_value.name,
                    )
                )
                spans.append(
                    ManifestSpan(
                        target_id=canonical_id,
                        line_start=callable_value.line_start,
                        line_end=callable_value.line_end,
                    )
                )
                annotations.extend(
                    ManifestAnnotation(
                        target_id=canonical_id,
                        role=ManifestAnnotationRole.DECORATOR,
                        expression=decorator,
                    )
                    for decorator in callable_value.decorators
                )
                parameters.extend(self.parameters(callable_id, callable_value.parameters))
            callable_aliases.extend(source_file.callable_aliases)
            member_relations.extend(source_file.member_relations)
            source_calls.extend(source_file.calls)
            declaration_relations.extend(
                ManifestDeclarationRelation(
                    source_symbol_id=relation.source_declaration_id,
                    kind=relation.kind,
                    target_reference=relation.target_reference,
                    target=relation.target,
                )
                for relation in source_file.declaration_relations
            )

        for edge in code_map.dependency_graph.edges:
            if edge.resolution is SourceDependencyResolution.RESOLVED:
                if edge.to_id is None:
                    raise ImplementationManifestValidationError(
                        ImplementationManifestViolation.MISSING_DEPENDENCY_TARGET_SOURCE, str(edge.from_id)
                    )
                target_kind = ManifestDependencyTargetKind.SOURCE
                target = str(edge.to_id)
            elif edge.resolution is SourceDependencyResolution.EXTERNAL:
                target_kind = ManifestDependencyTargetKind.EXTERNAL
                target = str(edge.specifier)
            else:
                target_kind = ManifestDependencyTargetKind.UNRESOLVED
                target = str(edge.specifier)
            dependency = ManifestDependency(
                source_id=str(edge.from_id),
                target_kind=target_kind,
                target=target,
                specifier=str(edge.specifier),
                resolution=edge.resolution,
                kind=edge.kind,
            )
            if dependency not in dependency_set:
                dependencies.append(dependency)
                dependency_set.add(dependency)

        return ImplementationManifest(
            producer=code_map.producer,
            source_manifest=code_map.extraction.manifest,
            namespaces=tuple(sorted(namespaces, key=self.ordering.key)),
            symbols=tuple(sorted(symbols, key=self.ordering.key)),
            callables=tuple(sorted(callables, key=self.ordering.key)),
            parameters=tuple(sorted(parameters, key=self.ordering.key)),
            signatures=tuple(sorted(signatures, key=self.ordering.key)),
            callable_aliases=tuple(sorted(callable_aliases, key=self.ordering.key)),
            member_relations=tuple(sorted(member_relations, key=self.ordering.key)),
            attributes=tuple(sorted(attributes, key=self.ordering.key)),
            annotations=tuple(sorted(annotations, key=self.ordering.key)),
            calls=tuple(sorted(source_calls, key=self.ordering.key)),
            declaration_relations=tuple(sorted(declaration_relations, key=self.ordering.key)),
            dependencies=tuple(sorted(dependencies, key=self.ordering.key)),
            spans=tuple(sorted(spans, key=self.ordering.key)),
        )

    def attributes(self, declaration: SourceDeclaration) -> tuple[ManifestAttribute, ...]:
        return tuple(
            ManifestAttribute(
                id=attribute.declaration_id,
                owner_symbol_id=declaration.declaration_id,
                name=attribute.name,
                is_optional=attribute.is_optional,
                visibility=attribute.visibility,
                visibility_origin=attribute.visibility_origin,
                visibility_convention=attribute.visibility_convention,
                modifiers=attribute.modifiers,
                origins=attribute.origins,
                member_kind=attribute.member_kind,
                assigned_values=attribute.assigned_values,
            )
            for attribute in declaration.properties
        )

    def declaration_annotations(self, declaration: SourceDeclaration) -> tuple[ManifestAnnotation, ...]:
        annotations = [
            ManifestAnnotation(
                target_id=declaration.declaration_id.canonical(),
                role=ManifestAnnotationRole.DECLARATION,
                expression=annotation,
            )
            for annotation in declaration.declaration_annotations
        ]
        return tuple(annotations)
