from typing import Literal, Self

from pydantic import model_validator

from ....shared.code.models.callables.source_call import SourceCall
from ....shared.code.models.callables.source_callable_alias import SourceCallableAlias
from ....shared.code.models.declarations.source_member_relation import SourceMemberRelation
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

    schema_version: Literal[12] = 12
    producer: CodeMapProducer
    source_manifest: SourceManifest
    namespaces: tuple[ManifestNamespace, ...]
    symbols: tuple[ManifestSymbol, ...]
    callables: tuple[ManifestCallable, ...]
    signatures: tuple[ManifestSignature, ...]
    callable_aliases: tuple[SourceCallableAlias, ...]
    member_relations: tuple[SourceMemberRelation, ...]
    parameters: tuple[ManifestParameter, ...]
    attributes: tuple[ManifestAttribute, ...]
    annotations: tuple[ManifestAnnotation, ...]
    calls: tuple[SourceCall, ...]
    declaration_relations: tuple[ManifestDeclarationRelation, ...]
    dependencies: tuple[ManifestDependency, ...]
    spans: tuple[ManifestSpan, ...]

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
