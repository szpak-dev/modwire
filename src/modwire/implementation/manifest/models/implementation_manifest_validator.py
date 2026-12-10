from dataclasses import dataclass, field

from ....shared.code.models.callables.source_call import SourceCall
from ....shared.code.models.callables.source_call_resolution import SourceCallResolution
from ....shared.code.models.callables.source_callable_alias import SourceCallableAlias
from ....shared.code.models.callables.source_overload_membership_kind import SourceOverloadMembershipKind
from ....shared.code.models.declarations.declaration_family import DeclarationFamily
from ....shared.code.models.declarations.source_binding_kind import SourceBindingKind
from ....shared.code.models.declarations.source_member_relation import SourceMemberRelation
from ....shared.code.models.declarations.source_member_relation_kind import SourceMemberRelationKind
from ....shared.code.models.declarations.source_property_candidate_relation import SourcePropertyCandidateRelation
from ....shared.code.models.declarations.source_scope_kind import SourceScopeKind
from ....shared.code.models.dependencies.source_dependency_resolution import SourceDependencyResolution
from ....shared.code.models.sources.source_manifest import SourceManifest
from .implementation_manifest_validation_error import ImplementationManifestValidationError
from .implementation_manifest_violation import ImplementationManifestViolation
from .manifest_annotation import ManifestAnnotation
from .manifest_attribute import ManifestAttribute
from .manifest_callable import ManifestCallable
from .manifest_declaration_relation import ManifestDeclarationRelation
from .manifest_dependency import ManifestDependency
from .manifest_dependency_target_kind import ManifestDependencyTargetKind
from .manifest_fact_ordering import ManifestFactOrdering
from .manifest_namespace import ManifestNamespace
from .manifest_parameter import ManifestParameter
from .manifest_signature import ManifestSignature
from .manifest_span import ManifestSpan
from .manifest_symbol import ManifestSymbol


@dataclass(frozen=True)
class ImplementationManifestValidator:
    source_manifest: SourceManifest
    namespaces: tuple[ManifestNamespace, ...]
    symbols: tuple[ManifestSymbol, ...]
    callables: tuple[ManifestCallable, ...]
    signatures: tuple[ManifestSignature, ...]
    callable_aliases: tuple[SourceCallableAlias, ...]
    member_relations: tuple[SourceMemberRelation | SourcePropertyCandidateRelation, ...]
    parameters: tuple[ManifestParameter, ...]
    attributes: tuple[ManifestAttribute, ...]
    annotations: tuple[ManifestAnnotation, ...]
    calls: tuple[SourceCall, ...]
    declaration_relations: tuple[ManifestDeclarationRelation, ...]
    dependencies: tuple[ManifestDependency, ...]
    spans: tuple[ManifestSpan, ...]
    ordering: ManifestFactOrdering = field(default_factory=ManifestFactOrdering)

    def validate(self) -> None:
        self.validate_collections()
        symbol_ids = {item.id.canonical() for item in self.symbols}
        callable_ids = {item.symbol_id.canonical() for item in self.callables}
        parameter_ids = {item.id for item in self.parameters}
        attribute_ids = {item.id.canonical() for item in self.attributes}
        self.validate_identities(symbol_ids, callable_ids, parameter_ids, attribute_ids)
        self.validate_references(symbol_ids, callable_ids, parameter_ids, attribute_ids)
        self.validate_payload_references(symbol_ids, callable_ids, attribute_ids)
        self.validate_calls(callable_ids)
        self.validate_dependencies()

    def validate_collections(self) -> None:
        collections = (
            ("namespaces", self.namespaces),
            ("symbols", self.symbols),
            ("callables", self.callables),
            ("parameters", self.parameters),
            ("signatures", self.signatures),
            ("callable aliases", self.callable_aliases),
            ("member relations", self.member_relations),
            ("attributes", self.attributes),
            ("annotations", self.annotations),
            ("calls", self.calls),
            ("declaration relations", self.declaration_relations),
            ("dependencies", self.dependencies),
            ("spans", self.spans),
        )
        for subject, collection in collections:
            keys = [self.ordering.key(item) for item in collection]
            self.require(
                keys == sorted(keys),
                ImplementationManifestViolation.NON_CANONICAL_ORDER,
                subject,
            )
            self.require(
                len(keys) == len(set(keys)),
                ImplementationManifestViolation.DUPLICATE_FACT,
                subject,
            )

    def validate_identities(
        self,
        symbol_ids: set[str],
        callable_ids: set[str],
        parameter_ids: set[str],
        attribute_ids: set[str],
    ) -> None:
        self.require(
            len(symbol_ids) == len(self.symbols),
            ImplementationManifestViolation.DUPLICATE_IDENTITY,
            "symbols",
        )
        self.require(
            len(callable_ids) == len(self.callables),
            ImplementationManifestViolation.DUPLICATE_IDENTITY,
            "callables",
        )
        self.require(
            len(parameter_ids) == len(self.parameters),
            ImplementationManifestViolation.DUPLICATE_IDENTITY,
            "parameters",
        )
        parameter_positions = {(item.owner_id.canonical(), item.position) for item in self.parameters}
        self.require(
            len(parameter_positions) == len(self.parameters),
            ImplementationManifestViolation.DUPLICATE_IDENTITY,
            "parameter positions",
        )
        self.require(
            len(attribute_ids) == len(self.attributes),
            ImplementationManifestViolation.DUPLICATE_IDENTITY,
            "attributes",
        )
        self.require(
            all(item.id == f"{item.owner_id.canonical()}:parameter:{item.position}" for item in self.parameters),
            ImplementationManifestViolation.INCONSISTENT_PARAMETER_IDENTITY,
            "parameter identities",
        )
        positions: dict[str, set[int]] = {}
        for parameter in self.parameters:
            positions.setdefault(parameter.owner_id.canonical(), set()).add(parameter.position)
        self.require(
            all(values == set(range(len(values))) for values in positions.values()),
            ImplementationManifestViolation.INCONSISTENT_PARAMETER_IDENTITY,
            "contiguous parameter positions",
        )
        for subject, identities in (
            ("signatures", [item.id.canonical() for item in self.signatures]),
            ("callable aliases", [item.declaration_id.canonical() for item in self.callable_aliases]),
        ):
            self.require(
                len(identities) == len(set(identities)), ImplementationManifestViolation.DUPLICATE_IDENTITY, subject
            )
        call_ids = {item.identity() for item in self.calls}
        self.require(
            len(call_ids) == len(self.calls),
            ImplementationManifestViolation.DUPLICATE_IDENTITY,
            "calls",
        )
        span_targets = {item.target_id for item in self.spans}
        self.require(
            len(span_targets) == len(self.spans),
            ImplementationManifestViolation.DUPLICATE_IDENTITY,
            "spans",
        )

    def validate_references(
        self,
        symbol_ids: set[str],
        callable_ids: set[str],
        parameter_ids: set[str],
        attribute_ids: set[str],
    ) -> None:
        source_ids = {str(item.source_id) for item in self.source_manifest.sources}
        signature_ids = {item.id.canonical() for item in self.signatures}
        parameter_owner_ids = callable_ids | signature_ids
        span_target_ids = symbol_ids | signature_ids
        self.require(
            all(str(item.id.source_id) in source_ids for item in self.symbols),
            ImplementationManifestViolation.UNKNOWN_REFERENCE,
            "symbol sources",
        )
        self.require(
            callable_ids <= symbol_ids,
            ImplementationManifestViolation.UNKNOWN_REFERENCE,
            "callable symbols",
        )
        self.require(
            all(item.owner_id.canonical() in parameter_owner_ids for item in self.parameters),
            ImplementationManifestViolation.UNKNOWN_REFERENCE,
            "parameter callables",
        )
        self.require(
            all(item.owner_symbol_id.canonical() in symbol_ids for item in self.attributes),
            ImplementationManifestViolation.UNKNOWN_REFERENCE,
            "attribute symbols",
        )
        targets = symbol_ids | parameter_ids | attribute_ids | signature_ids
        self.require(
            all(item.target_id in targets for item in self.annotations),
            ImplementationManifestViolation.UNKNOWN_REFERENCE,
            "annotation targets",
        )
        self.require(
            all(item.source_symbol_id.canonical() in symbol_ids for item in self.declaration_relations),
            ImplementationManifestViolation.UNKNOWN_REFERENCE,
            "declaration relation symbols",
        )
        self.require(
            all(item.target_id in span_target_ids for item in self.spans),
            ImplementationManifestViolation.UNKNOWN_REFERENCE,
            "span symbols",
        )
        self.require(
            all(str(item.source_id) in source_ids for item in self.calls),
            ImplementationManifestViolation.UNKNOWN_REFERENCE,
            "call sources",
        )
        self.require(
            all(item.source_callable_id.canonical() in callable_ids for item in self.calls),
            ImplementationManifestViolation.UNKNOWN_REFERENCE,
            "call source callables",
        )
        self.require(
            all(
                item.resolution is not SourceCallResolution.RESOLVED
                or (item.target_callable_id is not None and item.target_callable_id.canonical() in callable_ids)
                for item in self.calls
            ),
            ImplementationManifestViolation.UNKNOWN_REFERENCE,
            "call target callables",
        )
        self.require(
            all(item.source_id in source_ids for item in self.dependencies),
            ImplementationManifestViolation.UNKNOWN_REFERENCE,
            "dependency sources",
        )
        self.require(
            all(
                item.target_kind is not ManifestDependencyTargetKind.SOURCE or item.target in source_ids
                for item in self.dependencies
            ),
            ImplementationManifestViolation.UNKNOWN_REFERENCE,
            "dependency source targets",
        )

    def validate_payload_references(
        self,
        symbol_ids: set[str],
        callable_ids: set[str],
        attribute_ids: set[str],
    ) -> None:
        declaration_ids = {
            item.id.canonical()
            for item in self.symbols
            if item.id.family
            in (
                DeclarationFamily.CLASS,
                DeclarationFamily.ABSTRACT_CLASS,
                DeclarationFamily.INTERFACE,
                DeclarationFamily.TYPE,
            )
        }
        snapshots = {(item.source_id, item.content_digest) for item in self.source_manifest.sources}
        self.require(
            all((item.id.source_id, item.id.content_digest) in snapshots for item in self.symbols),
            ImplementationManifestViolation.UNKNOWN_REFERENCE,
            "symbol snapshots",
        )
        for callable_ in self.callables:
            self.require(
                callable_.callable_kind.declaration_family is callable_.symbol_id.family,
                ImplementationManifestViolation.UNKNOWN_REFERENCE,
                "callable identity family",
            )
            owner = callable_.owner
            method = callable_.symbol_id.family is DeclarationFamily.METHOD
            self.require(
                method != (owner.kind is SourceScopeKind.FILE),
                ImplementationManifestViolation.UNKNOWN_REFERENCE,
                "callable owner state",
            )
            if owner.kind is SourceBindingKind.RESOLVED:
                self.require(
                    owner.declaration_id.canonical() in declaration_ids
                    and owner.declaration_id.source_id == callable_.symbol_id.source_id
                    and owner.declaration_id.content_digest == callable_.symbol_id.content_digest,
                    ImplementationManifestViolation.UNKNOWN_REFERENCE,
                    "callable exact owner",
                )
        self.require(
            all(
                item.id.family is DeclarationFamily.SIGNATURE
                and item.owner_id.canonical() in declaration_ids
                and item.id.source_id == item.owner_id.source_id
                and item.id.content_digest == item.owner_id.content_digest
                for item in self.signatures
            ),
            ImplementationManifestViolation.UNKNOWN_REFERENCE,
            "signature owners",
        )
        self.require(
            all(
                item.target.kind is not SourceBindingKind.RESOLVED
                or item.target.declaration_id.canonical() in symbol_ids
                for item in self.declaration_relations
            ),
            ImplementationManifestViolation.UNKNOWN_REFERENCE,
            "declaration relation targets",
        )
        attributes = {item.id.canonical(): item for item in self.attributes}
        self.require(
            all(
                (item.id.source_id, item.id.content_digest) in snapshots
                and item.owner_symbol_id.canonical() in declaration_ids
                and item.id.content_digest == item.owner_symbol_id.content_digest
                for item in self.attributes
            ),
            ImplementationManifestViolation.UNKNOWN_REFERENCE,
            "property snapshots",
        )
        alias_ids = {item.declaration_id.canonical() for item in self.callable_aliases}
        alias_target_ids = callable_ids | alias_ids
        callable_owners = {item.symbol_id.canonical(): item.owner for item in self.callables}
        alias_owners = {item.declaration_id.canonical(): item.owner for item in self.callable_aliases}
        for alias in self.callable_aliases:
            self.require(
                (alias.declaration_id.source_id, alias.declaration_id.content_digest) in snapshots,
                ImplementationManifestViolation.UNKNOWN_REFERENCE,
                "callable alias snapshot",
            )
            self.require(
                alias.owner.kind is not SourceBindingKind.RESOLVED
                or (
                    alias.owner.declaration_id.canonical() in declaration_ids
                    and alias.owner.declaration_id.source_id == alias.declaration_id.source_id
                    and alias.owner.declaration_id.content_digest == alias.declaration_id.content_digest
                ),
                ImplementationManifestViolation.UNKNOWN_REFERENCE,
                "callable alias owner",
            )
            self.require(
                alias.target.kind is not SourceBindingKind.RESOLVED
                or alias.target.declaration_id.canonical() in alias_target_ids,
                ImplementationManifestViolation.UNKNOWN_REFERENCE,
                "callable alias target",
            )
            if alias.target.kind is SourceBindingKind.RESOLVED:
                target_id = alias.target.declaration_id.canonical()
                target_owner = (
                    alias_owners[target_id]
                    if alias.target.declaration_id.family is DeclarationFamily.CALLABLE_ALIAS
                    else callable_owners[target_id]
                )
                self.require(
                    alias.target.declaration_id.source_id == alias.declaration_id.source_id
                    and alias.target.declaration_id.content_digest == alias.declaration_id.content_digest
                    and target_owner == alias.owner,
                    ImplementationManifestViolation.UNKNOWN_REFERENCE,
                    "callable alias target owner",
                )
        for relation in self.member_relations:
            if relation.kind is SourceMemberRelationKind.PROPERTY_CANDIDATE:
                self.require(
                    (
                        relation.source_declaration_id.canonical() in callable_ids
                        or relation.source_declaration_id.canonical() in declaration_ids
                    )
                    and relation.owner_declaration_id.canonical() in declaration_ids
                    and relation.source_declaration_id.source_id == relation.owner_declaration_id.source_id
                    and relation.source_declaration_id.content_digest == relation.owner_declaration_id.content_digest,
                    ImplementationManifestViolation.UNKNOWN_REFERENCE,
                    "property candidate source and owner",
                )
                if relation.source_declaration_id.canonical() in callable_ids:
                    owner = callable_owners[relation.source_declaration_id.canonical()]
                    self.require(
                        owner.kind is SourceBindingKind.RESOLVED
                        and owner.declaration_id == relation.owner_declaration_id,
                        ImplementationManifestViolation.UNKNOWN_REFERENCE,
                        "property candidate method owner",
                    )
                continue
            self.require(
                relation.source_declaration_id.canonical() in callable_ids,
                ImplementationManifestViolation.UNKNOWN_REFERENCE,
                "member relation source",
            )
            owner = callable_owners[relation.source_declaration_id.canonical()]
            self.require(
                owner.kind is SourceBindingKind.RESOLVED,
                ImplementationManifestViolation.UNKNOWN_REFERENCE,
                "member relation source owner",
            )
            if relation.target.kind is SourceBindingKind.RESOLVED:
                target_id = relation.target.declaration_id.canonical()
                self.require(
                    target_id in attribute_ids,
                    ImplementationManifestViolation.UNKNOWN_REFERENCE,
                    "member relation property",
                )
                self.require(
                    owner.kind is SourceBindingKind.RESOLVED
                    and owner.declaration_id == attributes[target_id].owner_symbol_id,
                    ImplementationManifestViolation.UNKNOWN_REFERENCE,
                    "member relation snapshot",
                )
        groups: dict[str, int] = {}
        for callable in self.callables:
            if callable.overload.membership_kind is SourceOverloadMembershipKind.GROUP:
                self.require(
                    callable.overload.source_id == callable.symbol_id.source_id
                    and callable.overload.content_digest == callable.symbol_id.content_digest
                    and callable.overload.callable_kind is callable.callable_kind
                    and callable.overload.placement == callable.placement
                    and callable.overload.name == callable.name,
                    ImplementationManifestViolation.INCONSISTENT_OVERLOAD,
                    callable.symbol_id.canonical(),
                )
                key = self.ordering.key(callable.overload)
                groups[key] = groups.get(key, 0) + 1
        self.require(
            all(count >= 2 for count in groups.values()),
            ImplementationManifestViolation.INCONSISTENT_OVERLOAD,
            "overload group cardinality",
        )

    def validate_calls(self, callable_ids: set[str]) -> None:
        self.require(
            all(
                (item.resolution is SourceCallResolution.RESOLVED and item.target_callable_id is not None)
                or (item.resolution is not SourceCallResolution.RESOLVED and item.target_callable_id is None)
                for item in self.calls
            ),
            ImplementationManifestViolation.INCONSISTENT_CALL,
            "call target resolutions",
        )
        self.require(
            all(
                item.source_callable_id.canonical() in callable_ids
                and item.source_callable_id.source_id == item.source_id
                for item in self.calls
            ),
            ImplementationManifestViolation.INCONSISTENT_CALL_SOURCE,
            "call source ownership",
        )

    def validate_dependencies(self) -> None:
        expected_resolutions = {
            ManifestDependencyTargetKind.SOURCE: SourceDependencyResolution.RESOLVED,
            ManifestDependencyTargetKind.EXTERNAL: SourceDependencyResolution.EXTERNAL,
            ManifestDependencyTargetKind.UNRESOLVED: SourceDependencyResolution.UNRESOLVED,
        }
        self.require(
            all(expected_resolutions[item.target_kind] == item.resolution for item in self.dependencies),
            ImplementationManifestViolation.INCONSISTENT_DEPENDENCY,
            "dependency target resolutions",
        )

    def require(
        self,
        condition: bool,
        violation: ImplementationManifestViolation,
        subject: str,
    ) -> None:
        if not condition:
            raise ImplementationManifestValidationError(violation, subject)
