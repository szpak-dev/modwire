import ast
from dataclasses import dataclass, field
from functools import cached_property, singledispatchmethod

from .....shared.code.models.callables.source_anonymous_callable import SourceAnonymousCallable
from .....shared.code.models.callables.source_call import SourceCall
from .....shared.code.models.callables.source_callable import SourceCallable
from .....shared.code.models.callables.source_callable_kind import SourceCallableKind
from .....shared.code.models.callables.source_callable_value import SourceCallableValue
from .....shared.code.models.callables.source_class_method import SourceClassMethod
from .....shared.code.models.callables.source_function import SourceFunction
from .....shared.code.models.declarations.declaration_identity import DeclarationIdentity
from .....shared.code.models.declarations.source_binding_kind import SourceBindingKind
from .....shared.code.models.declarations.source_declaration import SourceDeclaration
from .....shared.code.models.declarations.source_declaration_relation import SourceDeclarationRelation
from .....shared.code.models.declarations.source_declaration_scope import SourceDeclarationScope
from .....shared.code.models.declarations.source_file_scope import SourceFileScope
from .....shared.code.models.declarations.source_member_relation import SourceMemberRelation
from .....shared.code.models.declarations.source_namespace import SourceNamespace
from .....shared.code.models.declarations.source_no_namespace import SourceNoNamespace
from .....shared.code.models.declarations.source_placement import SourcePlacement
from .....shared.code.models.declarations.source_property_candidate_relation import SourcePropertyCandidateRelation
from .....shared.code.models.declarations.source_resolved_target import SourceResolvedTarget
from .....shared.code.models.declarations.source_unresolved_reason import SourceUnresolvedReason
from .....shared.code.models.declarations.source_unresolved_target import SourceUnresolvedTarget
from .....shared.code.models.source_types.enum_member_form import SourceEnumMemberTypeForm
from .....shared.code.models.source_types.imported_member_form import SourceImportedMemberTypeForm
from .....shared.code.models.source_types.kind import SourceTypeKind
from .....shared.code.models.source_types.named_form import SourceNamedTypeForm
from .....shared.code.models.sources.source_export import SourceExport
from .....shared.code.models.sources.source_import import SourceImport
from .....shared.code.models.values.source_class_property import SourceClassProperty
from .....shared.code.models.values.source_value import SourceValue
from ...models.extractor_invariant_error import ExtractorInvariantError
from ...models.extractor_invariant_violation import ExtractorInvariantViolation
from ..observations.import_candidate import PythonImportCandidate
from ..observations.inventory_evidence import PythonInventoryEvidence
from .contribution import PythonSemanticContribution
from .library_symbol import PythonLibrarySymbol
from .type_observation import PythonTypeObservation


@dataclass(frozen=True)
class PythonSemanticCatalog:
    scope_identities: dict[ast.AST, DeclarationIdentity]
    binding_scopes: dict[ast.AST, ast.AST]
    bindings: dict[tuple[ast.AST, str], tuple[ast.AST, ...]]
    import_bindings: dict[tuple[ast.AST, str], tuple[PythonImportCandidate, ...]]
    import_positions: dict[ast.alias, int]
    assignment_bindings: dict[tuple[ast.AST, str], tuple[ast.expr, ...]]
    scope_directives: dict[tuple[ast.AST, str], ast.Global | ast.Nonlocal]
    member_mutations: tuple[tuple[ast.Attribute, ast.AST], ...]
    callable_kinds: dict[ast.AST, SourceCallableKind]
    inventory: PythonInventoryEvidence
    unresolved_bindings: dict[ast.AST, dict[str, SourceUnresolvedReason]]
    wildcard_scopes: frozenset[ast.AST]
    named_forms: dict[tuple[str, ast.AST, frozenset[str]], SourceNamedTypeForm] = field(
        default_factory=dict[tuple[str, ast.AST, frozenset[str]], SourceNamedTypeForm]
    )
    named_observations: dict[tuple[str, ast.AST, frozenset[str]], PythonTypeObservation] = field(
        default_factory=dict[tuple[str, ast.AST, frozenset[str]], PythonTypeObservation]
    )
    optional_parameters: dict[ast.AST, set[str]] = field(default_factory=dict[ast.AST, set[str]])
    type_observations: dict[tuple[ast.expr, ast.AST, frozenset[str]], PythonTypeObservation] = field(
        default_factory=dict[tuple[ast.expr, ast.AST, frozenset[str]], PythonTypeObservation]
    )
    library_references: dict[tuple[str, ast.AST], PythonLibrarySymbol] = field(
        default_factory=dict[tuple[str, ast.AST], PythonLibrarySymbol]
    )
    enum_members: dict[tuple[DeclarationIdentity, str], SourceEnumMemberTypeForm] = field(
        default_factory=dict[tuple[DeclarationIdentity, str], SourceEnumMemberTypeForm]
    )
    enum_member_targets: set[ast.AST] = field(default_factory=set[ast.AST])
    enum_classes: dict[ast.ClassDef, bool] = field(default_factory=dict[ast.ClassDef, bool])
    enum_exclusions: dict[ast.ClassDef, tuple[frozenset[str], bool]] = field(
        default_factory=dict[ast.ClassDef, tuple[frozenset[str], bool]]
    )
    placements: dict[ast.AST, SourcePlacement] = field(default_factory=dict[ast.AST, SourcePlacement])
    generic_names: dict[ast.AST, frozenset[str]] = field(default_factory=dict[ast.AST, frozenset[str]])
    visible_generic_names: dict[ast.AST, frozenset[str]] = field(default_factory=dict[ast.AST, frozenset[str]])
    receiver_names: dict[ast.AST, str] = field(default_factory=dict[ast.AST, str])
    parameter_bindings: dict[ast.AST, tuple[str, ...]] = field(default_factory=dict[ast.AST, tuple[str, ...]])
    lookup_parents: dict[ast.AST, ast.AST] = field(default_factory=dict[ast.AST, ast.AST])
    imports: tuple[SourceImport, ...] = field(default_factory=tuple)
    exports: tuple[SourceExport, ...] = field(default_factory=tuple)
    namespaces: tuple[SourceNamespace, ...] = field(default_factory=tuple)
    declarations: tuple[SourceDeclaration, ...] = field(default_factory=tuple)
    functions: tuple[SourceFunction, ...] = field(default_factory=tuple)
    values: tuple[SourceValue, ...] = field(default_factory=tuple)
    methods: tuple[SourceClassMethod, ...] = field(default_factory=tuple)
    callable_values: tuple[SourceCallableValue, ...] = field(default_factory=tuple)
    anonymous_callables: tuple[SourceAnonymousCallable, ...] = field(default_factory=tuple)
    calls: tuple[SourceCall, ...] = field(default_factory=tuple)
    declaration_relations: tuple[SourceDeclarationRelation, ...] = field(default_factory=tuple)
    member_relations: tuple[SourceMemberRelation | SourcePropertyCandidateRelation, ...] = field(default_factory=tuple)
    properties: dict[DeclarationIdentity, tuple[SourceClassProperty, ...]] = field(
        default_factory=dict[DeclarationIdentity, tuple[SourceClassProperty, ...]]
    )
    line_count: int = 0
    code_line_count: int = 0
    public_symbol_count: int = 0

    def combine(self, contribution: PythonSemanticContribution) -> "PythonSemanticCatalog":
        properties = dict(self.properties)
        for name, items in contribution.properties.items():
            current = properties[name] if name in properties else ()
            properties[name] = (*current, *items)
        return PythonSemanticCatalog(
            scope_identities=self.scope_identities,
            binding_scopes=self.binding_scopes,
            bindings=self.bindings,
            import_bindings=self.import_bindings,
            import_positions=self.import_positions,
            assignment_bindings=self.assignment_bindings,
            scope_directives=self.scope_directives,
            member_mutations=self.member_mutations,
            callable_kinds=self.callable_kinds,
            inventory=self.inventory,
            unresolved_bindings=self.unresolved_bindings,
            wildcard_scopes=self.wildcard_scopes,
            named_forms=self.named_forms,
            named_observations=self.named_observations,
            optional_parameters=self.optional_parameters,
            type_observations=self.type_observations,
            library_references=self.library_references,
            enum_classes=self.enum_classes,
            enum_members=self.enum_members,
            enum_member_targets=self.enum_member_targets,
            enum_exclusions=self.enum_exclusions,
            placements=self.placements,
            generic_names=self.generic_names,
            visible_generic_names=self.visible_generic_names,
            receiver_names=self.receiver_names,
            parameter_bindings=self.parameter_bindings,
            lookup_parents=self.lookup_parents,
            imports=(*self.imports, *contribution.imports),
            exports=(*self.exports, *contribution.exports),
            namespaces=(*self.namespaces, *contribution.namespaces),
            declarations=(*self.declarations, *contribution.declarations),
            functions=(*self.functions, *contribution.functions),
            values=(*self.values, *contribution.values),
            methods=(*self.methods, *contribution.methods),
            callable_values=(*self.callable_values, *contribution.callable_values),
            anonymous_callables=(*self.anonymous_callables, *contribution.anonymous_callables),
            calls=(*self.calls, *contribution.calls),
            declaration_relations=(*self.declaration_relations, *contribution.declaration_relations),
            member_relations=(*self.member_relations, *contribution.member_relations),
            properties=properties,
            line_count=self.line_count + contribution.line_count,
            code_line_count=self.code_line_count + contribution.code_line_count,
            public_symbol_count=self.public_symbol_count + contribution.public_symbol_count,
        )

    @cached_property
    def methods_by_identity(self) -> dict[DeclarationIdentity, SourceClassMethod]:
        return {method.declaration_id: method for method in self.methods}

    def canonical_callables(self) -> tuple[SourceCallable, ...]:
        callables: tuple[SourceCallable, ...] = (
            *self.functions,
            *self.methods,
            *self.callable_values,
            *self.anonymous_callables,
        )
        return tuple(sorted(callables, key=lambda item: item.declaration_id.ordinal))

    def placement(self, scope: ast.AST) -> SourcePlacement:
        if scope not in self.placements:
            self.placements[scope] = SourcePlacement(
                lexical_scope=self.lexical_scope(scope), namespace=SourceNoNamespace()
            )
        return self.placements[scope]

    @singledispatchmethod
    def lexical_scope(self, scope: ast.AST) -> SourceDeclarationScope | SourceFileScope:
        return SourceDeclarationScope(declaration_id=self.scope_identities[scope])

    @lexical_scope.register
    def module_scope(self, scope: ast.Module) -> SourceDeclarationScope | SourceFileScope:
        return SourceFileScope()

    def receiver_name(self, node: ast.AST) -> str:
        if node not in self.receiver_names:
            self.receiver_names[node] = self.read_receiver_name(node)
        return self.receiver_names[node]

    @singledispatchmethod
    def read_receiver_name(self, node: ast.AST) -> str:
        return ""

    @read_receiver_name.register(ast.FunctionDef)
    @read_receiver_name.register(ast.AsyncFunctionDef)
    def function_receiver(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
        if self.callable_kinds[node] not in {
            SourceCallableKind.INSTANCE_METHOD,
            SourceCallableKind.CONSTRUCTOR,
            SourceCallableKind.TYPE_METHOD,
        }:
            return ""
        arguments = (*node.args.posonlyargs, *node.args.args)
        return arguments[0].arg if arguments else ""

    def parameter_names(self, scope: ast.AST) -> tuple[str, ...]:
        if scope not in self.parameter_bindings:
            self.parameter_bindings[scope] = self.read_parameter_names(scope)
        return self.parameter_bindings[scope]

    @singledispatchmethod
    def read_parameter_names(self, scope: ast.AST) -> tuple[str, ...]:
        return ()

    @read_parameter_names.register(ast.FunctionDef)
    @read_parameter_names.register(ast.AsyncFunctionDef)
    @read_parameter_names.register(ast.Lambda)
    def callable_parameters(self, scope: ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda) -> tuple[str, ...]:
        arguments = scope.args
        names = tuple(item.arg for item in (*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs))
        if arguments.vararg is not None:
            names = (*names, arguments.vararg.arg)
        if arguments.kwarg is not None:
            names = (*names, arguments.kwarg.arg)
        return names

    def lookup_parent(self, scope: ast.AST) -> ast.AST:
        if scope not in self.lookup_parents:
            self.lookup_parents[scope] = self.read_lookup_parent(scope)
        return self.lookup_parents[scope]

    @singledispatchmethod
    def read_lookup_parent(self, scope: ast.AST) -> ast.AST:
        return scope

    @read_lookup_parent.register
    def skip_class_lookup(self, scope: ast.ClassDef) -> ast.AST:
        return self.lookup_parent(self.binding_scopes[scope])

    @cached_property
    def unresolved_targets(self) -> dict[SourceUnresolvedReason, SourceUnresolvedTarget]:
        return {reason: SourceUnresolvedTarget(reason=reason) for reason in SourceUnresolvedReason}

    def resolve(
        self, reference: str, binding_scope: ast.AST
    ) -> tuple[SourceResolvedTarget | SourceUnresolvedTarget, ast.AST]:
        parts = reference.split(".")
        scope = binding_scope
        position = 0
        while True:
            name = parts[position]
            if scope in self.unresolved_bindings and name in self.unresolved_bindings[scope]:
                return self.unresolved_targets[self.unresolved_bindings[scope][name]], scope
            if scope in self.wildcard_scopes:
                return self.unresolved_targets[SourceUnresolvedReason.EXTERNAL], scope
            key = (scope, name)
            matches = self.bindings[key] if key in self.bindings else ()
            if position == 0 and name == self.receiver_name(scope):
                if matches:
                    return self.unresolved_targets[SourceUnresolvedReason.DYNAMIC], scope
                if len(parts) == 1:
                    return SourceResolvedTarget(declaration_id=self.scope_identities[self.binding_scopes[scope]]), scope
                scope = self.binding_scopes[scope]
                position += 1
                continue
            if name in self.parameter_names(scope):
                return self.unresolved_targets[SourceUnresolvedReason.DYNAMIC], scope
            if len(matches) > 1:
                return self.unresolved_targets[SourceUnresolvedReason.AMBIGUOUS], scope
            if matches:
                scope = matches[0]
                position += 1
                if position == len(parts):
                    return SourceResolvedTarget(declaration_id=self.scope_identities[scope]), scope
                continue
            if position > 0:
                return self.unresolved_targets[SourceUnresolvedReason.UNOBSERVED], scope
            if scope not in self.binding_scopes:
                return self.unresolved_targets[SourceUnresolvedReason.EXTERNAL], scope
            callable_scope = scope in self.callable_kinds
            scope = self.binding_scopes[scope]
            if callable_scope:
                scope = self.lookup_parent(scope)

    def imported_member(
        self, owner: str, member: str, binding_scope: ast.AST
    ) -> SourceImportedMemberTypeForm | SourceUnresolvedTarget:
        root = owner.partition(".")[0]
        key = (binding_scope, root)
        if (
            binding_scope in self.wildcard_scopes
            or root in self.parameter_names(binding_scope)
            or key in self.library_shadowed_bindings
            or key in self.assignment_bindings
            or (key in self.bindings and self.bindings[key])
        ):
            return self.unresolved_targets[SourceUnresolvedReason.DYNAMIC]
        if key not in self.import_bindings or len(self.import_bindings[key]) != 1:
            return self.unresolved_targets[SourceUnresolvedReason.AMBIGUOUS]
        imported = self.import_bindings[key][0]
        if self.member_mutations:
            reference = self.import_reference(imported, f"{owner}.{member}")
            while "." in reference:
                if reference in self.mutated_import_references:
                    return self.unresolved_targets[SourceUnresolvedReason.DYNAMIC]
                reference = reference.rpartition(".")[0]
        return self.member_from_import(imported.node, imported.alias, owner, member)

    def import_reference(self, imported: PythonImportCandidate, reference: str) -> str:
        origin = (
            f"{imported.path}.{imported.alias.name}"
            if imported.is_relative
            else self.imported_name(imported.node, imported.alias)
        )
        return f"{origin}.{reference.partition('.')[2]}"

    @cached_property
    def mutated_import_references(self) -> frozenset[str]:
        mutations: set[str] = set()
        for target, scope in self.member_mutations:
            for reference in self.assignment_references(target):
                root = reference.partition(".")[0]
                _, binding_scope = self.resolve(root, scope)
                key = (binding_scope, root)
                if key in self.import_bindings:
                    for imported in self.import_bindings[key]:
                        mutations.add(self.import_reference(imported, reference))
        return frozenset(mutations)

    @singledispatchmethod
    def member_from_import(
        self, node: ast.Import | ast.ImportFrom, alias: ast.alias, owner: str, member: str
    ) -> SourceImportedMemberTypeForm | SourceUnresolvedTarget:
        raise ExtractorInvariantError(ExtractorInvariantViolation.UNSUPPORTED_IMPORT_CANDIDATE, type(node).__name__)

    @member_from_import.register
    def module_member(
        self, node: ast.Import, alias: ast.alias, owner: str, member: str
    ) -> SourceImportedMemberTypeForm | SourceUnresolvedTarget:
        module, separator, name = owner.rpartition(".")
        if not separator or module != (alias.asname or alias.name):
            return self.unresolved_targets[SourceUnresolvedReason.UNOBSERVED]
        return SourceImportedMemberTypeForm(
            kind=SourceTypeKind.IMPORTED_MEMBER,
            import_index=self.import_positions[alias],
            owner_name=name,
            member_name=member,
        )

    @member_from_import.register
    def symbol_member(
        self, node: ast.ImportFrom, alias: ast.alias, owner: str, member: str
    ) -> SourceImportedMemberTypeForm | SourceUnresolvedTarget:
        if owner != (alias.asname or alias.name):
            return self.unresolved_targets[SourceUnresolvedReason.UNOBSERVED]
        return SourceImportedMemberTypeForm(
            kind=SourceTypeKind.IMPORTED_MEMBER,
            import_index=self.import_positions[alias],
            owner_name=alias.name,
            member_name=member,
        )

    def previous_binding(
        self, name: str, scope: ast.AST, before: DeclarationIdentity
    ) -> SourceResolvedTarget | SourceUnresolvedTarget:
        target: SourceResolvedTarget | SourceUnresolvedTarget = self.unresolved_targets[
            SourceUnresolvedReason.UNOBSERVED
        ]
        key = (scope, name)
        if key not in self.bindings:
            return target
        for node in self.bindings[key]:
            identity = self.scope_identities[node]
            if identity.ordinal >= before.ordinal:
                continue
            if target.kind is SourceBindingKind.UNRESOLVED or identity.ordinal > target.declaration_id.ordinal:
                target = SourceResolvedTarget(declaration_id=identity)
        return target

    @cached_property
    def library_symbols(self) -> dict[str, PythonLibrarySymbol]:
        return {
            symbol.value: symbol for symbol in PythonLibrarySymbol if symbol is not PythonLibrarySymbol.UNRECOGNIZED
        }

    def library_symbol(self, reference: str, binding_scope: ast.AST) -> PythonLibrarySymbol:
        key = (reference, binding_scope)
        if key not in self.library_references:
            symbol = self.read_library_symbol(reference, binding_scope)
            self.library_references[key] = (
                PythonLibrarySymbol.UNRECOGNIZED
                if symbol is not PythonLibrarySymbol.UNRECOGNIZED and symbol in self.invalidated_library_symbols
                else symbol
            )
        return self.library_references[key]

    @cached_property
    def invalidated_library_symbols(self) -> frozenset[PythonLibrarySymbol]:
        return frozenset(
            symbol
            for target, scope in self.member_mutations
            for reference in self.assignment_references(target)
            for symbol in self.possible_library_symbols(reference, scope)
        )

    @cached_property
    def assignment_origins(self) -> dict[tuple[ast.AST, str], tuple[tuple[ast.expr, ast.AST], ...]]:
        origins: dict[tuple[ast.AST, str], list[tuple[ast.expr, ast.AST]]] = {}
        for (scope, name), expressions in self.assignment_bindings.items():
            key = (self.binding_origin_scope(name, scope), name)
            if key not in origins:
                origins[key] = []
            origins[key].extend((expression, scope) for expression in expressions)
        return {key: tuple(values) for key, values in origins.items()}

    @cached_property
    def import_origins(self) -> dict[tuple[ast.AST, str], tuple[PythonImportCandidate, ...]]:
        origins: dict[tuple[ast.AST, str], list[PythonImportCandidate]] = {}
        for (scope, name), imports in self.import_bindings.items():
            key = (self.binding_origin_scope(name, scope), name)
            if key not in origins:
                origins[key] = []
            origins[key].extend(imports)
        return {key: tuple(values) for key, values in origins.items()}

    @cached_property
    def library_shadowed_bindings(self) -> frozenset[tuple[ast.AST, str]]:
        return frozenset(
            (self.binding_origin_scope(name, scope), name)
            for scope, name in self.scope_directives
            if (scope, name) in self.bindings
            or (scope, name) in self.assignment_bindings
            or (scope, name) in self.import_bindings
            or (scope in self.unresolved_bindings and name in self.unresolved_bindings[scope])
        )

    def binding_origin_scope(self, name: str, scope: ast.AST) -> ast.AST:
        key = (scope, name)
        if key in self.scope_directives and scope in self.binding_scopes:
            return self.directed_scope(self.scope_directives[key], name, scope)
        return scope

    @cached_property
    def library_suffixes(self) -> frozenset[str]:
        return frozenset(
            ".".join(parts[index:])
            for name in self.library_symbols
            for parts in (name.split("."),)
            for index in range(1, len(parts))
        )

    @singledispatchmethod
    def directed_scope(self, directive: ast.Global | ast.Nonlocal, name: str, scope: ast.AST) -> ast.AST:
        parent = self.lookup_parent(self.binding_scopes[scope])
        while parent in self.binding_scopes:
            key = (parent, name)
            if key not in self.scope_directives and (
                key in self.bindings
                or key in self.assignment_bindings
                or key in self.import_bindings
                or name in self.parameter_names(parent)
                or (parent in self.unresolved_bindings and name in self.unresolved_bindings[parent])
            ):
                break
            parent = self.lookup_parent(self.binding_scopes[parent])
        return parent

    @directed_scope.register
    def global_scope(self, directive: ast.Global, name: str, scope: ast.AST) -> ast.AST:
        while scope in self.binding_scopes:
            scope = self.binding_scopes[scope]
        return scope

    def possible_library_symbols(self, reference: str, binding_scope: ast.AST) -> frozenset[PythonLibrarySymbol]:
        pending = [(reference, binding_scope)]
        visited: set[tuple[ast.AST, str]] = set()
        symbols: set[PythonLibrarySymbol] = set()
        while pending:
            current, scope = pending.pop()
            name, separator, suffix = current.partition(".")
            if separator and suffix not in self.library_suffixes:
                continue
            while True:
                scope = self.binding_origin_scope(name, scope)
                key = (scope, name)
                state = (scope, current)
                if state in visited:
                    break
                visited.add(state)
                if key in self.import_origins:
                    for imported in self.import_origins[key]:
                        canonical = self.imported_name(imported.node, imported.alias) + separator + suffix
                        if not imported.is_relative and canonical in self.library_symbols:
                            symbols.add(self.library_symbols[canonical])
                if key in self.assignment_origins:
                    for expression, source_scope in self.assignment_origins[key]:
                        pending.extend(
                            (alias + separator + suffix, source_scope)
                            for alias in self.assignment_references(expression)
                        )
                if key in self.import_origins or key in self.assignment_origins or key in self.bindings:
                    break
                if name in self.parameter_names(scope):
                    break
                if scope in self.unresolved_bindings and name in self.unresolved_bindings[scope]:
                    break
                if scope not in self.binding_scopes:
                    break
                scope = self.lookup_parent(self.binding_scopes[scope])
        return frozenset(symbols)

    @singledispatchmethod
    def assignment_references(self, expression: ast.expr) -> tuple[str, ...]:
        return ()

    @assignment_references.register
    def named_assignment_reference(self, expression: ast.Name) -> tuple[str, ...]:
        return (expression.id,)

    @assignment_references.register
    def attribute_assignment_references(self, expression: ast.Attribute) -> tuple[str, ...]:
        return tuple(f"{reference}.{expression.attr}" for reference in self.assignment_references(expression.value))

    @assignment_references.register(ast.Tuple)
    @assignment_references.register(ast.List)
    @assignment_references.register(ast.Set)
    def sequence_assignment_references(self, expression: ast.Tuple | ast.List | ast.Set) -> tuple[str, ...]:
        return tuple(reference for item in expression.elts for reference in self.assignment_references(item))

    @assignment_references.register
    def conditional_assignment_references(self, expression: ast.IfExp) -> tuple[str, ...]:
        return (*self.assignment_references(expression.body), *self.assignment_references(expression.orelse))

    @assignment_references.register
    def boolean_assignment_references(self, expression: ast.BoolOp) -> tuple[str, ...]:
        return tuple(reference for item in expression.values for reference in self.assignment_references(item))

    @assignment_references.register(ast.NamedExpr)
    @assignment_references.register(ast.Starred)
    def wrapped_assignment_references(self, expression: ast.NamedExpr | ast.Starred) -> tuple[str, ...]:
        return self.assignment_references(expression.value)

    @assignment_references.register(ast.ListComp)
    @assignment_references.register(ast.SetComp)
    @assignment_references.register(ast.GeneratorExp)
    def comprehension_assignment_references(
        self, expression: ast.ListComp | ast.SetComp | ast.GeneratorExp
    ) -> tuple[str, ...]:
        return self.assignment_references(expression.elt)

    @assignment_references.register
    def mapping_assignment_references(self, expression: ast.Dict) -> tuple[str, ...]:
        return tuple(
            reference
            for item in (*expression.keys, *expression.values)
            if item is not None
            for reference in self.assignment_references(item)
        )

    @assignment_references.register
    def mapping_comprehension_references(self, expression: ast.DictComp) -> tuple[str, ...]:
        return (*self.assignment_references(expression.key), *self.assignment_references(expression.value))

    @assignment_references.register
    def subscript_assignment_references(self, expression: ast.Subscript) -> tuple[str, ...]:
        return self.assignment_references(expression.value)

    def read_library_symbol(self, reference: str, binding_scope: ast.AST) -> PythonLibrarySymbol:
        name, separator, suffix = reference.partition(".")
        scope = binding_scope
        while True:
            scope = self.binding_origin_scope(name, scope)
            key = (scope, name)
            if key in self.library_shadowed_bindings:
                return PythonLibrarySymbol.UNRECOGNIZED
            if scope in self.wildcard_scopes or name in self.parameter_names(scope):
                return PythonLibrarySymbol.UNRECOGNIZED
            if scope in self.unresolved_bindings and name in self.unresolved_bindings[scope]:
                if self.unresolved_bindings[scope][name] is not SourceUnresolvedReason.EXTERNAL:
                    return PythonLibrarySymbol.UNRECOGNIZED
            if key in self.bindings and self.bindings[key]:
                return PythonLibrarySymbol.UNRECOGNIZED
            if key in self.import_bindings:
                imports = self.import_bindings[key]
                if len(imports) != 1 or imports[0].is_relative:
                    return PythonLibrarySymbol.UNRECOGNIZED
                imported = imports[0]
                canonical = self.imported_name(imported.node, imported.alias) + separator + suffix
                break
            if scope not in self.binding_scopes:
                if separator:
                    return PythonLibrarySymbol.UNRECOGNIZED
                canonical = f"builtins.{reference}"
                break
            scope = self.lookup_parent(self.binding_scopes[scope])
        if canonical in self.library_symbols:
            return self.library_symbols[canonical]
        return PythonLibrarySymbol.UNRECOGNIZED

    def library_member(self, owner: PythonLibrarySymbol, member: str) -> PythonLibrarySymbol:
        canonical = f"{owner.value}.{member}"
        if canonical in self.library_symbols:
            return self.library_symbols[canonical]
        return PythonLibrarySymbol.UNRECOGNIZED

    @singledispatchmethod
    def imported_name(self, node: ast.Import | ast.ImportFrom, alias: ast.alias) -> str:
        raise ExtractorInvariantError(ExtractorInvariantViolation.UNSUPPORTED_IMPORT_CANDIDATE, type(node).__name__)

    @imported_name.register
    def module_import_name(self, node: ast.Import, alias: ast.alias) -> str:
        return alias.name if alias.asname else alias.name.split(".", 1)[0]

    @imported_name.register
    def member_import_name(self, node: ast.ImportFrom, alias: ast.alias) -> str:
        if node.module is None:
            raise ExtractorInvariantError(ExtractorInvariantViolation.UNSUPPORTED_IMPORT_CANDIDATE, alias.name)
        return f"{node.module}.{alias.name}"
