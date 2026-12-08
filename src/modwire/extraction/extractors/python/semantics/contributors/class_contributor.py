import ast
from dataclasses import dataclass

from wireup import injectable

from ......shared.code.models.declarations.declaration_family import DeclarationFamily
from ......shared.code.models.declarations.source_conventional_visibility import SourceConventionalVisibility
from ......shared.code.models.declarations.source_declaration import SourceDeclaration
from ......shared.code.models.declarations.source_declaration_payload_kind import SourceDeclarationPayloadKind
from ......shared.code.models.declarations.source_modifier_kind import SourceModifierKind
from ......shared.code.models.declarations.source_ordinary_declaration_payload import SourceOrdinaryDeclarationPayload
from ......shared.code.models.declarations.source_symbol_kind import SourceSymbolKind
from ......shared.code.models.declarations.source_visibility import SourceVisibility
from ......shared.code.models.declarations.source_visibility_convention_kind import SourceVisibilityConventionKind
from ......shared.code.models.declarations.source_visibility_origin import SourceVisibilityOrigin
from ......shared.code.models.inventories.inventory_coverage import InventoryCoverage
from ......shared.code.models.inventories.inventory_status import InventoryStatus
from ......shared.code.models.inventories.member_inventory_coverage import MemberInventoryCoverage
from ...observations.class_candidate import PythonClassCandidate
from ...observations.inventory_evidence import PythonInventoryEvidence
from ...observations.source_context import PythonSourceContext
from ...observations.source_observation import PythonSourceObservation
from ..catalog import PythonSemanticCatalog
from ..contribution import PythonSemanticContribution
from ..library_symbol import PythonLibrarySymbol
from ..policies.enum_reader import PythonEnumReader
from ..policies.source_type_reader import PythonSourceTypeReader
from ..policies.visibility_policy import PythonVisibilityPolicy
from ..reader import PythonSemanticContributor
from ..type_context import PythonTypeContext


@injectable(as_type=PythonSemanticContributor, qualifier="30-class")
@dataclass(frozen=True)
class ClassSemanticContributor(PythonSemanticContributor):
    visibility: PythonVisibilityPolicy
    types: PythonSourceTypeReader
    enums: PythonEnumReader

    @property
    def order(self) -> int:
        return 30

    def contribute(
        self, observation: PythonSourceObservation, catalog: PythonSemanticCatalog, context: PythonSourceContext
    ) -> PythonSemanticContribution:
        return PythonSemanticContribution(
            declarations=tuple(self.declaration(candidate, catalog, context) for candidate in observation.classes)
        )

    def declaration(
        self, candidate: PythonClassCandidate, catalog: PythonSemanticCatalog, context: PythonSourceContext
    ) -> SourceDeclaration:
        annotation_context = PythonTypeContext(context, catalog, candidate.binding_scope, frozenset()).for_declaration(
            candidate.node
        )
        member_context = PythonTypeContext(context, catalog, candidate.node, frozenset())
        identity = catalog.scope_identities[candidate.node]
        methods = tuple(item for item in catalog.methods if item.owner_declaration_id == identity)
        abstract_ids = {
            catalog.scope_identities[member]
            for member in candidate.node.body
            if PythonLibrarySymbol.ABSTRACT_METHOD in self.types.callable_decorators(member, member_context)
        }
        abstract = tuple(item for item in methods if item.declaration_id in abstract_ids)
        start, end = candidate.source_span
        return SourceDeclaration(
            declaration_id=identity,
            kind=SourceSymbolKind.ENUM
            if self.enums.is_enum(candidate.node, annotation_context)
            else SourceSymbolKind.ABSTRACT_CLASS
            if identity.family is DeclarationFamily.ABSTRACT_CLASS
            else SourceSymbolKind.CLASS,
            name=candidate.node.name,
            visibility=SourceVisibility.PUBLIC,
            visibility_origin=SourceVisibilityOrigin.LANGUAGE_DEFAULT,
            visibility_convention=SourceConventionalVisibility(
                kind=SourceVisibilityConventionKind.NAMING, value=self.visibility.classify(candidate.node.name)
            ),
            modifiers=tuple(
                SourceModifierKind.FINAL
                for decorator in candidate.node.decorator_list
                if self.types.library_symbol(decorator, annotation_context)
                in (PythonLibrarySymbol.TYPING_FINAL_DECORATOR, PythonLibrarySymbol.EXTENSIONS_FINAL_DECORATOR)
            ),
            type_parameters=self.types.type_parameters(tuple(candidate.node.type_params), annotation_context),
            payload=SourceOrdinaryDeclarationPayload(kind=SourceDeclarationPayloadKind.ORDINARY),
            declaration_annotations=tuple(ast.unparse(item) for item in candidate.node.decorator_list),
            methods=tuple(item for item in methods if item.declaration_id not in abstract_ids),
            abstract_methods=abstract,
            properties=catalog.properties[identity] if identity in catalog.properties else (),
            line_count=end - start + 1,
            placement=catalog.placement(candidate.binding_scope),
            inventory=self.inventory(candidate, catalog.inventory),
        )

    def inventory(self, candidate: PythonClassCandidate, evidence: PythonInventoryEvidence) -> MemberInventoryCoverage:
        methods = tuple(evidence.methods[candidate.node])
        properties = (*evidence.properties[candidate.node], *evidence.unowned_properties)
        method_coverage = InventoryCoverage(
            status=InventoryStatus.INCOMPLETE if methods else InventoryStatus.COMPLETE, limitations=methods
        )
        return MemberInventoryCoverage(
            methods=method_coverage,
            abstract_methods=method_coverage,
            properties=InventoryCoverage(
                status=InventoryStatus.INCOMPLETE if properties else InventoryStatus.COMPLETE, limitations=properties
            ),
            signatures=InventoryCoverage(status=InventoryStatus.NOT_APPLICABLE, limitations=()),
        )
