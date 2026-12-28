from dataclasses import dataclass

from wireup import injectable

from ......shared.code.models.declarations.source_declaration_relation import SourceDeclarationRelation
from ......shared.code.models.declarations.source_declaration_relation_kind import SourceDeclarationRelationKind
from ......shared.code.models.source_types.kind import SourceTypeKind
from ...observations.source_context import PythonSourceContext
from ...observations.source_observation import PythonSourceObservation
from ..catalog import PythonSemanticCatalog
from ..contribution import PythonSemanticContribution
from ..policies.expression_reference_reader import PythonExpressionReferenceReader
from ..policies.source_type_reader import PythonSourceTypeReader
from ..reader import PythonSemanticContributor
from ..type_context import PythonTypeContext


@injectable(as_type=PythonSemanticContributor, qualifier="80-declaration-relation")
@dataclass(frozen=True)
class DeclarationRelationSemanticContributor(PythonSemanticContributor):
    references: PythonExpressionReferenceReader
    types: PythonSourceTypeReader

    @property
    def order(self) -> int:
        return 80

    def contribute(
        self,
        observation: PythonSourceObservation,
        catalog: PythonSemanticCatalog,
        context: PythonSourceContext,
    ) -> PythonSemanticContribution:
        relations: list[SourceDeclarationRelation] = []
        for candidate in observation.declaration_relations:
            reference = self.references.read(candidate)
            target_type = self.types.read(
                candidate.base,
                PythonTypeContext(
                    context, catalog, candidate.source.binding_scope, frozenset()
                ).for_declaration(candidate.source.node),
            )
            form = target_type.root.form
            target = (
                form.target
                if form.kind is SourceTypeKind.NAMED
                else catalog.resolve(reference, candidate.source.binding_scope)[0]
            )
            relations.append(
                SourceDeclarationRelation(
                    source_declaration_id=catalog.scope_identities[candidate.source.node],
                    kind=SourceDeclarationRelationKind.EXTENDS,
                    target_reference=reference,
                    target=target,
                    target_type=target_type,
                )
            )
        return PythonSemanticContribution(declaration_relations=tuple(relations))
