import ast
from abc import ABC, abstractmethod
from collections.abc import Hashable, Mapping
from dataclasses import dataclass
from functools import cached_property

from wireup import injectable

from .....shared.code.models.callables.source_callable_kind import SourceCallableKind
from .....shared.code.models.declarations.declaration_family import DeclarationFamily
from .....shared.code.models.declarations.declaration_identity import DeclarationIdentity
from .....shared.code.models.declarations.source_unresolved_reason import SourceUnresolvedReason
from ..observations.import_candidate import PythonImportCandidate
from ..observations.source_context import PythonSourceContext
from ..observations.source_observation import PythonSourceObservation
from .callables.classifier import PythonCallableClassifier
from .catalog import PythonSemanticCatalog
from .classes.classifier import PythonClassClassifier
from .contribution import PythonSemanticContribution
from .policies.declaration_identity_factory import PythonDeclarationIdentityFactory
from .policies.enum_reader import PythonEnumReader
from .policies.type_alias_classifier import PythonTypeAliasClassifier
from .type_context import PythonTypeContext


class PythonSemanticContributor(ABC):
    @property
    @abstractmethod
    def order(self) -> int:
        raise NotImplementedError

    @abstractmethod
    def contribute(
        self,
        observation: PythonSourceObservation,
        catalog: PythonSemanticCatalog,
        context: PythonSourceContext,
    ) -> PythonSemanticContribution:
        raise NotImplementedError


class PythonSemanticReader(ABC):
    @abstractmethod
    def read(self, observation: PythonSourceObservation, context: PythonSourceContext) -> PythonSemanticCatalog:
        raise NotImplementedError


@injectable(as_type=PythonSemanticReader)
@dataclass(frozen=True)
class OrderedPythonSemanticReader(PythonSemanticReader):
    contributors: Mapping[Hashable, PythonSemanticContributor]
    classes: PythonClassClassifier
    callables: PythonCallableClassifier
    identities: PythonDeclarationIdentityFactory
    aliases: PythonTypeAliasClassifier
    enums: PythonEnumReader

    @cached_property
    def ordered_contributors(self) -> tuple[PythonSemanticContributor, ...]:
        return tuple(sorted(self.contributors.values(), key=lambda item: item.order))

    def read(self, observation: PythonSourceObservation, context: PythonSourceContext) -> PythonSemanticCatalog:
        catalog = self.index(observation, context)
        self.enums.index_members(observation.classes, observation.properties, catalog, context)
        for contributor in self.ordered_contributors:
            catalog = catalog.combine(contributor.contribute(observation, catalog, context))
        return catalog

    def index(self, observation: PythonSourceObservation, context: PythonSourceContext) -> PythonSemanticCatalog:
        identities: dict[ast.AST, DeclarationIdentity] = {}
        scopes: dict[ast.AST, ast.AST] = {}
        kinds: dict[ast.AST, SourceCallableKind] = {}
        unresolved = {
            scope: {name: SourceUnresolvedReason.DYNAMIC for name in names}
            for scope, names in observation.unresolved_bindings.items()
        }
        wildcard_scopes: set[ast.AST] = set()
        import_bindings: dict[tuple[ast.AST, str], list[PythonImportCandidate]] = {}
        import_positions: dict[ast.alias, int] = {}
        for position, imported in enumerate(observation.imports):
            import_positions[imported.alias] = position
            if imported.alias.name == "*":
                wildcard_scopes.add(imported.binding_scope)
                continue
            if imported.binding_scope not in unresolved:
                unresolved[imported.binding_scope] = {}
            name = imported.alias.asname or imported.alias.name.split(".", 1)[0]
            key = (imported.binding_scope, name)
            if key not in import_bindings:
                import_bindings[key] = []
            import_bindings[key].append(imported)
            if name not in unresolved[imported.binding_scope]:
                unresolved[imported.binding_scope][name] = SourceUnresolvedReason.EXTERNAL
        bindings: dict[tuple[ast.AST, str], list[ast.AST]] = {}
        for declaration in observation.classes:
            scopes[declaration.node] = declaration.binding_scope
            key = (declaration.binding_scope, declaration.node.name)
            if key not in bindings:
                bindings[key] = []
            bindings[key].append(declaration.node)
        for callable_ in observation.callables:
            scopes[callable_.node] = callable_.binding_scope
            key = (callable_.binding_scope, callable_.name)
            if key not in bindings:
                bindings[key] = []
            bindings[key].append(callable_.node)
        for value in observation.values:
            scopes[value.target] = value.binding_scope
            key = (value.binding_scope, value.target.id)
            if key not in bindings:
                bindings[key] = []
            bindings[key].append(value.target)
        callable_values = {candidate.identity_node for candidate in observation.callables}
        property_targets = {candidate.target for candidate in observation.properties}
        catalog = PythonSemanticCatalog(
            scope_identities=identities,
            binding_scopes=scopes,
            bindings={key: tuple(nodes) for key, nodes in bindings.items()},
            import_bindings={key: tuple(imports) for key, imports in import_bindings.items()},
            import_positions=import_positions,
            assignment_bindings=observation.assignment_bindings,
            scope_directives=observation.scope_directives,
            member_mutations=observation.member_mutations,
            callable_kinds=kinds,
            inventory=observation.inventory,
            unresolved_bindings=unresolved,
            wildcard_scopes=frozenset(wildcard_scopes),
        )
        for declaration in observation.classes:
            annotation_context = PythonTypeContext(
                context, catalog, declaration.binding_scope, frozenset()
            ).for_declaration(declaration.node)
            identities[declaration.node] = self.identities.create(
                context,
                self.classes.classify(declaration, annotation_context),
                declaration.qualified_name,
                declaration.ordinal,
            )
        for callable_ in observation.callables:
            annotation_context = PythonTypeContext(context, catalog, callable_.binding_scope, frozenset())
            kind = self.callables.classify(callable_, annotation_context)
            kinds[callable_.node] = kind
            identities[callable_.node] = self.identities.create(
                context, kind.declaration_family, callable_.qualified_name, callable_.ordinal
            )
        for value in observation.values:
            annotation_context = PythonTypeContext(context, catalog, value.binding_scope, frozenset())
            if self.aliases.is_alias(value, annotation_context):
                identities[value.target] = self.identities.create(
                    context, DeclarationFamily.TYPE, value.qualified_name, value.ordinal
                )
            elif value.target.id == "__all__" or value.target in callable_values or value.target in property_targets:
                del scopes[value.target]
                key = (value.binding_scope, value.target.id)
                catalog.bindings[key] = tuple(node for node in catalog.bindings[key] if node is not value.target)
                if value.target not in callable_values:
                    if value.binding_scope not in unresolved:
                        unresolved[value.binding_scope] = {}
                    unresolved[value.binding_scope][value.target.id] = SourceUnresolvedReason.DYNAMIC
            else:
                identities[value.target] = self.identities.create(
                    context, DeclarationFamily.VALUE, value.qualified_name, value.ordinal
                )
        return catalog
