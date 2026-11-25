import ast
from abc import ABC, abstractmethod
from collections.abc import Hashable, Mapping
from dataclasses import dataclass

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

    def read(self, observation: PythonSourceObservation, context: PythonSourceContext) -> PythonSemanticCatalog:
        catalog = self.index(observation, context)
        for contributor in sorted(self.contributors.values(), key=lambda item: item.order):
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
        for imported in observation.imports:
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
        for declaration in observation.classes:
            identities[declaration.node] = self.identities.create(
                context, self.classes.classify(declaration), declaration.qualified_name, declaration.ordinal
            )
            scopes[declaration.node] = declaration.binding_scope
        for callable in observation.callables:
            kind = self.callables.classify(callable)
            kinds[callable.node] = kind
            identities[callable.node] = self.identities.create(
                context, kind.declaration_family, callable.qualified_name, callable.ordinal
            )
            scopes[callable.node] = callable.binding_scope
        callable_values = {candidate.identity_node for candidate in observation.callables}
        property_targets = {candidate.target for candidate in observation.properties}
        for value in observation.values:
            identities[value.target] = self.identities.create(
                context, DeclarationFamily.VALUE, value.qualified_name, value.ordinal
            )
            scopes[value.target] = value.binding_scope
        bindings: dict[tuple[ast.AST, str], list[ast.AST]] = {}
        for node, scope in scopes.items():
            key = (scope, identities[node].qualified_name.rsplit(".", 1)[-1])
            if key not in bindings:
                bindings[key] = []
            bindings[key].append(node)
        catalog = PythonSemanticCatalog(
            scope_identities=identities,
            binding_scopes=scopes,
            bindings={key: tuple(nodes) for key, nodes in bindings.items()},
            import_bindings={key: tuple(imports) for key, imports in import_bindings.items()},
            callable_kinds=kinds,
            inventory=observation.inventory,
            unresolved_bindings=unresolved,
            wildcard_scopes=frozenset(wildcard_scopes),
        )
        for value in observation.values:
            annotation_context = PythonTypeContext(context, catalog, value.binding_scope, frozenset())
            if self.aliases.is_alias(value, annotation_context):
                identities[value.target] = self.identities.create(
                    context, DeclarationFamily.TYPE, value.qualified_name, value.ordinal
                )
            elif value.target.id == "__all__" or value.target in callable_values or value.target in property_targets:
                del identities[value.target]
                del scopes[value.target]
                key = (value.binding_scope, value.target.id)
                catalog.bindings[key] = tuple(node for node in catalog.bindings[key] if node is not value.target)
                if value.target not in callable_values:
                    if value.binding_scope not in unresolved:
                        unresolved[value.binding_scope] = {}
                    unresolved[value.binding_scope][value.target.id] = SourceUnresolvedReason.DYNAMIC
        return catalog
