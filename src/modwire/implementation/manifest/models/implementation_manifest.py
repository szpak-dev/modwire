from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from ....shared.code.models.callables.source_call import SourceCall
from ....shared.code.models.callables.source_callable_alias import SourceCallableAlias
from ....shared.code.models.declarations.source_member_relation import SourceMemberRelation
from ....shared.code.models.declarations.source_property_candidate_relation import SourcePropertyCandidateRelation
from ....shared.code.models.maps.code_map_producer import CodeMapProducer
from ....shared.code.models.sources.source_manifest import SourceManifest
from ....shared.values.models.value_model import ValueModel
from .implementation_manifest_validator import ImplementationManifestValidator
from .manifest_annotation import ManifestAnnotation
from .manifest_attribute import ManifestAttribute
from .manifest_callable import ManifestCallable
from .manifest_declaration_relation import ManifestDeclarationRelation
from .manifest_dependency import ManifestDependency
from .manifest_namespace import ManifestNamespace
from .manifest_parameter import ManifestParameter
from .manifest_signature import ManifestSignature
from .manifest_span import ManifestSpan
from .manifest_symbol import ManifestSymbol


class ImplementationManifest(ValueModel):
    """A versioned, language-neutral statement of observed implementation facts and provenance."""

    schema_version: Literal[13] = Field(default=13, description="Version of the published document schema.")
    producer: CodeMapProducer = Field(
        description="Modwire and extractor provenance with declared observation capabilities."
    )
    source_manifest: SourceManifest = Field(description="Canonical source inventory and its content identity.")
    namespaces: tuple[ManifestNamespace, ...] = Field(description="Observed namespaces in this inventory.")
    symbols: tuple[ManifestSymbol, ...] = Field(description="Observed symbols in this inventory.")
    callables: tuple[ManifestCallable, ...] = Field(description="Observed callables in this inventory.")
    signatures: tuple[ManifestSignature, ...] = Field(description="Observed signatures in this inventory.")
    callable_aliases: tuple[SourceCallableAlias, ...] = Field(
        description="Observed callable aliases in this inventory."
    )
    member_relations: tuple[
        Annotated[SourceMemberRelation | SourcePropertyCandidateRelation, Field(discriminator="kind")], ...
    ] = Field(description="Observed accessor relationships and unresolved property candidates in this inventory.")
    parameters: tuple[ManifestParameter, ...] = Field(
        description="Parameters in source order, including explicit unsupported observations."
    )
    attributes: tuple[ManifestAttribute, ...] = Field(description="Observed attributes in this inventory.")
    annotations: tuple[ManifestAnnotation, ...] = Field(description="Observed annotations in this inventory.")
    calls: tuple[SourceCall, ...] = Field(description="Observed calls in this inventory.")
    declaration_relations: tuple[ManifestDeclarationRelation, ...] = Field(
        description="Observed declaration relations in this inventory."
    )
    dependencies: tuple[ManifestDependency, ...] = Field(description="Observed dependencies in this inventory.")
    spans: tuple[ManifestSpan, ...] = Field(description="Observed spans in this inventory.")

    @model_validator(mode="after")
    def validate_facts(self) -> Self:
        """Validate canonical ordering, identity uniqueness, and fact references."""
        ImplementationManifestValidator(
            source_manifest=self.source_manifest,
            namespaces=self.namespaces,
            symbols=self.symbols,
            callables=self.callables,
            signatures=self.signatures,
            callable_aliases=self.callable_aliases,
            member_relations=self.member_relations,
            parameters=self.parameters,
            attributes=self.attributes,
            annotations=self.annotations,
            calls=self.calls,
            declaration_relations=self.declaration_relations,
            dependencies=self.dependencies,
            spans=self.spans,
        ).validate()
        return self
