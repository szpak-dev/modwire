#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';
import { once } from 'node:events';
import { ScriptKind, ts } from 'ts-morph';

type Family = 'class' | 'abstract_class' | 'interface' | 'type' | 'namespace' | 'function' | 'method' | 'property' | 'value' | 'callable' | 'signature' | 'callable_alias';
type CallableKind = 'function' | 'instance_method' | 'static_method' | 'constructor' | 'callable_value' | 'anonymous';
interface Identity { source_id: string; content_digest: string; family: Family; qualified_name: string; ordinal: number }
type Target = { kind: 'resolved'; declaration_id: Identity } | { kind: 'unresolved'; reason: 'external' | 'dynamic' | 'ambiguous' | 'unobserved' };
type Container = { kind: 'file' } | { kind: 'declaration'; declaration_id: Identity };
interface BlockSpan { start_utf8_offset: number; end_utf8_offset: number }
type Scope = Container | ({ kind: 'block'; container: Container } & BlockSpan);
interface Placement { lexical_scope: Scope; namespace: { kind: 'none' } | { kind: 'member'; namespace_reference: string; target: Target } }
type ParameterBinding = { kind: 'named'; name: string } | { kind: 'pattern'; syntax: string; bound_names: string[] } | { kind: 'anonymous' };
type ParameterDefault = { kind: 'absent' } | { kind: 'authored'; expression: string };
interface ParameterMetadata { kind: 'positional_only' | 'variadic_positional'; binding: ParameterBinding; default: ParameterDefault; is_optional: boolean; is_by_reference: boolean }
interface TypeLimitation { node_path: number[]; reason: 'unsupported_syntax'; location: { kind: 'source'; start_line: number; end_line: number }; syntax: { kind: 'observed'; expression: string } }
type TypeForm = { kind: 'absent' | 'unsupported' | 'no_result' } | { kind: 'named'; name: string; target: Target } | { kind: 'enum_member'; owner_declaration_id: Identity; member_declaration_id: Identity } | { kind: 'union' | 'intersection' | 'array' } | { kind: 'tuple'; element_mode: 'fixed' | 'repeated' } | { kind: 'callable'; parameter_mode: 'ordered'; parameter_metadata: ParameterMetadata[] };
interface TypeTree { form: TypeForm; children: TypeTree[] }
interface SourceType { root: TypeTree; limitations: TypeLimitation[] }
interface TypeParameter { name: string; kind: 'type'; bound_kind: 'none' | 'upper'; bounds: SourceType[]; default: SourceType; variance: 'undeclared' | 'invariant' | 'covariant' | 'contravariant' }
interface Parameter extends ParameterMetadata { type: SourceType }
interface Limitation { kind: 'unsupported_syntax' | 'dynamic_structure' | 'unresolved_ownership'; location: { kind: 'source'; start_line: number; end_line: number }; description: string }
interface Coverage { status: 'complete' | 'incomplete' | 'not_applicable'; limitations: Limitation[] }
interface SymbolMetadata { visibility: 'public' | 'protected' | 'private'; visibility_origin: 'explicit' | 'language_default'; visibility_convention: { kind: 'absent' }; modifiers: ('readonly')[] }
type Overload = { membership_kind: 'standalone' } | { membership_kind: 'group'; source_id: string; content_digest: string; placement: Placement; name: string; callable_kind: CallableKind };
interface OverloadEvidence { declarations: number; bodies: number }
interface Callable extends SymbolMetadata { declaration_id: Identity; source_id: string; name: string; qualified_name: string; kind: CallableKind; declaration_annotations: string[]; line_start: number; line_end: number; line_count: number; parameters: Parameter[]; return_type: SourceType; type_parameters: TypeParameter[]; role: 'declaration' | 'body'; overload: Overload; decorators: string[]; docstring: string; placement: Placement }
interface FunctionCallable extends Callable { kind: 'function' }
interface AnonymousCallable extends Callable { kind: 'anonymous' }
interface MethodCallable extends Callable { kind: 'instance_method' | 'static_method' | 'constructor'; owner_declaration_id: Identity }
interface UnresolvedMethodCallable extends Callable { kind: 'instance_method' | 'static_method' | 'constructor'; owner: { kind: 'unresolved'; reason: 'dynamic' }; receiver_reference: string }
interface ValueCallable extends Callable { kind: 'callable_value'; declaration_kind: 'constant' | 'assignment'; value_kind: 'value_callable'; scope: 'module' | 'local' }
interface PropertyOrigin { kind: 'field' | 'accessor' | 'promoted_parameter' | 'enum_member'; placement: Placement; line_start: number; line_end: number }
interface AssignedValue { kind: 'unassigned' | 'unresolved'; expression: string; reference: string }
type PropertyPayload = { kind: 'ordinary' } | { kind: 'enum_member'; backing_type: SourceType };
interface Property extends SymbolMetadata { declaration_id: Identity; owner_declaration_id: Identity; name: string; type: SourceType; payload: PropertyPayload; is_optional: boolean; origins: PropertyOrigin[]; member_kind: 'static' | 'instance'; placement: Placement; assigned_values: AssignedValue[] }
interface Signature { declaration_id: Identity; owner_declaration_id: Identity; kind: 'call' | 'construct' | 'index'; parameters: Parameter[]; return_type: SourceType; type_parameters: TypeParameter[]; line_start: number; line_end: number; placement: Placement }
type DeclarationPayload = { kind: 'ordinary' | 'object_alias' | 'signature_alias' } | { kind: 'alias'; target: SourceType };
interface MemberInventory { methods: Coverage; abstract_methods: Coverage; properties: Coverage; signatures: Coverage }
interface Declaration extends SymbolMetadata { declaration_id: Identity; kind: string; name: string; declaration_annotations: string[]; line_count: number; methods: MethodCallable[]; abstract_methods: MethodCallable[]; properties: Property[]; signatures: Signature[]; type_parameters: TypeParameter[]; payload: DeclarationPayload; inventory: MemberInventory; placement: Placement }
interface Value extends SymbolMetadata { declaration_id: Identity; name: string; line_count: number; declaration_kind: string; value_kind: string; scope: string; placement: Placement }
interface MemberRelation { source_declaration_id: Identity; kind: 'getter_of' | 'setter_of'; target: Target }
interface FileInventory { declarations: Coverage; functions: Coverage; values: Coverage; callable_values: Coverage; anonymous_callables: Coverage; namespaces: Coverage; exports: Coverage; unresolved_methods: Coverage; callable_aliases: Coverage; member_relations: Coverage }
interface Namespace { kind: 'namespace' | 'module'; declaration_id: Identity; placement: Placement }
interface Export { name: string; local_name: string; kind: string; crossing_type: string; path: string; is_relative: boolean; normalized_path: string; is_reexport: boolean; is_default: boolean; is_aliased: boolean; statement_id: number; binding: { kind: 'resolved'; declaration_ids: Identity[] } | { kind: 'unresolved'; reason: 'external' | 'dynamic' | 'ambiguous' | 'unobserved' } }
interface Import { path: string; is_relative: boolean; normalized_path: string; imported_name: string; is_aliased: boolean; crossing_type: string; file_barrier_crossed: boolean; statement_id: number; join_key: string; uses_joined_import: boolean; imported_symbols: { name: string; alias: string; is_aliased: boolean; is_default: boolean; is_namespace: boolean; is_star: boolean }[] }
interface Call { source_callable_id: Identity; ordinal: number; target_callable_id: Identity | null; source_id: string; line: number; expression: string; resolution: string; target_name: string }
interface Relation { source_declaration_id: Identity; kind: string; target_reference: string; target: Target; target_type: SourceType }
interface ExtractedFile { imports: Import[]; exports: Export[]; namespaces: Namespace[]; declarations: Declaration[]; functions: FunctionCallable[]; values: Value[]; callable_values: ValueCallable[]; anonymous_callables: AnonymousCallable[]; unresolved_methods: UnresolvedMethodCallable[]; callable_aliases: never[]; member_relations: MemberRelation[]; calls: Call[]; declaration_relations: Relation[]; inventory: FileInventory; line_count: number; code_line_count: number; public_symbol_count: number }
type CallableNode = ts.FunctionDeclaration | ts.FunctionExpression | ts.ArrowFunction | ts.MethodDeclaration | ts.MethodSignature | ts.ConstructorDeclaration | ts.GetAccessorDeclaration | ts.SetAccessorDeclaration;
type SignatureNode = ts.CallSignatureDeclaration | ts.ConstructSignatureDeclaration | ts.IndexSignatureDeclaration | ts.FunctionTypeNode | ts.ConstructorTypeNode;
type DeclarationNode = ts.ClassDeclaration | ts.ClassExpression | ts.InterfaceDeclaration | ts.TypeAliasDeclaration | ts.EnumDeclaration;

class SourceParseFailure extends Error {
    constructor(readonly sourcePath: string, readonly line: number, readonly column: number, readonly diagnostic: string) { super(diagnostic); }
}
class SourceInvariantFailure extends Error {}
class InputContractFailure extends Error {}

interface NativeEntry { local: number; index: number }
class NativeTable<T extends object> {
    readonly values: T[] = [];
    readonly keys = new Map<string, NativeEntry>();
    offset = 0;
    constructor(readonly references: WeakMap<object, NativeEntry>) {}
    add(value: T, key: readonly unknown[]): number {
        const retained = this.references.get(value);
        if (retained !== undefined) return retained.local;
        const encoded = JSON.stringify(key);
        let entry = this.keys.get(encoded);
        if (entry === undefined) {
            entry = { local: this.values.length, index: 0 };
            this.keys.set(encoded, entry);
            this.values.push(value);
        }
        this.references.set(value, entry);
        return entry.local;
    }
    place(offset: number): void {
        this.offset = offset;
        for (const entry of this.keys.values()) entry.index = offset + entry.local;
    }
}
class NativeSourceRecord {
    readonly references = new WeakMap<object, NativeEntry>();
    readonly identities = new NativeTable<Identity>(this.references);
    readonly targets = new NativeTable<Target>(this.references);
    readonly coverages = new NativeTable<Coverage>(this.references);
    readonly member_inventories = new NativeTable<MemberInventory>(this.references);
    readonly namespaces = new NativeTable<Placement['namespace']>(this.references);
    readonly placements = new NativeTable<Placement>(this.references);
    readonly assignments = new NativeTable<AssignedValue>(this.references);
    readonly visibility_conventions = new NativeTable<SymbolMetadata['visibility_convention']>(this.references);
    readonly callable_memberships = new NativeTable<Overload>(this.references);
    readonly parameter_defaults = new NativeTable<ParameterDefault>(this.references);
    readonly parameter_metadata = new NativeTable<ParameterMetadata>(this.references);
    readonly type_nodes = new NativeTable<TypeTree>(this.references);
    readonly types = new NativeTable<SourceType>(this.references);
    readonly property_payloads = new NativeTable<PropertyPayload>(this.references);
    readonly declaration_payloads = new NativeTable<DeclarationPayload>(this.references);
    readonly parameters = new NativeTable<Parameter>(this.references);
    readonly tables = {
        identities: this.identities, targets: this.targets, coverages: this.coverages,
        member_inventories: this.member_inventories, namespaces: this.namespaces, placements: this.placements,
        assignments: this.assignments, visibility_conventions: this.visibility_conventions,
        callable_memberships: this.callable_memberships, parameter_defaults: this.parameter_defaults,
        parameter_metadata: this.parameter_metadata, type_nodes: this.type_nodes, types: this.types,
        declaration_payloads: this.declaration_payloads, property_payloads: this.property_payloads, parameters: this.parameters,
    };
    identity(value: Identity): number {
        return this.identities.add(value, [value.family, value.qualified_name, value.ordinal]);
    }
    target(value: Target): number {
        return this.targets.add(value, value.kind === 'resolved' ? [value.kind, this.identity(value.declaration_id)] : [value.kind, value.reason]);
    }
    coverage(value: Coverage): number { return this.coverages.add(value, [value.status, value.limitations]); }
    placement(value: Placement): number {
        const namespace = value.namespace;
        const namespaceKey = this.namespaces.add(namespace, namespace.kind === 'none' ? [namespace.kind] : [namespace.kind, namespace.namespace_reference, this.target(namespace.target)]);
        const scope = value.lexical_scope;
        const container = scope.kind === 'block' ? scope.container : scope;
        const containerKey = container.kind === 'file' ? [container.kind] : [container.kind, this.identity(container.declaration_id)];
        return this.placements.add(value, [namespaceKey, scope.kind, containerKey, ...(scope.kind === 'block' ? [scope.start_utf8_offset, scope.end_utf8_offset] : [])]);
    }
    metadataKey(value: ParameterMetadata): readonly unknown[] {
        const defaultKey = this.parameter_defaults.add(value.default, value.default.kind === 'absent' ? ['absent'] : ['authored', value.default.expression]);
        return [value.kind, value.binding, defaultKey, value.is_optional, value.is_by_reference];
    }
    typeNode(value: TypeTree): number {
        const retained = this.references.get(value);
        if (retained !== undefined) return retained.local;
        const form = value.form;
        const formKey = form.kind === 'enum_member' ? [form.kind, this.identity(form.owner_declaration_id), this.identity(form.member_declaration_id)] : form.kind === 'named' ? [form.kind, form.name, this.target(form.target)] : form.kind === 'tuple' ? [form.kind, form.element_mode] : form.kind === 'callable'
            ? [form.kind, form.parameter_mode, form.parameter_metadata.map(item => this.parameter_metadata.add(item, this.metadataKey(item)))] : [form.kind];
        return this.type_nodes.add(value, [formKey, value.children.map(child => this.typeNode(child))]);
    }
    type(value: SourceType): number { return this.types.add(value, [this.typeNode(value.root), value.limitations]); }
    parameter(value: Parameter): void { this.parameters.add(value, [...this.metadataKey(value), this.type(value.type)]); }
    typeParameters(values: TypeParameter[]): void {
        for (const value of values) { for (const bound of value.bounds) this.type(bound); this.type(value.default); }
    }
    symbol(value: SymbolMetadata & { declaration_id: Identity; placement: Placement }): void {
        this.identity(value.declaration_id);
        this.placement(value.placement);
        this.visibility_conventions.add(value.visibility_convention, [value.visibility_convention.kind]);
    }
    callable(value: Callable): void {
        this.symbol(value);
        for (const parameter of value.parameters) this.parameter(parameter);
        this.type(value.return_type);
        this.typeParameters(value.type_parameters);
        const overload = value.overload;
        this.callable_memberships.add(overload, overload.membership_kind === 'standalone' ? ['standalone'] : ['group', this.placement(overload.placement), overload.name, overload.callable_kind]);
    }
    collect(facts: ExtractedFile): void {
        for (const value of facts.declarations) {
            this.symbol(value);
            this.typeParameters(value.type_parameters);
            const payload = value.payload;
            this.declaration_payloads.add(payload, payload.kind === 'alias' ? [payload.kind, this.type(payload.target)] : [payload.kind]);
            const inventory = value.inventory;
            this.member_inventories.add(inventory, [this.coverage(inventory.methods), this.coverage(inventory.abstract_methods), this.coverage(inventory.properties), this.coverage(inventory.signatures)]);
            for (const method of [...value.methods, ...value.abstract_methods]) { this.identity(method.owner_declaration_id); this.callable(method); }
            for (const property of value.properties) {
                this.symbol(property);
                this.identity(property.owner_declaration_id);
                this.type(property.type);
                const payload = property.payload;
                this.property_payloads.add(payload, payload.kind === 'enum_member' ? [payload.kind, this.type(payload.backing_type)] : [payload.kind]);
                for (const origin of property.origins) this.placement(origin.placement);
                for (const assigned of property.assigned_values) this.assignments.add(assigned, [assigned.kind, assigned.expression, assigned.reference]);
            }
            for (const signature of value.signatures) {
                this.identity(signature.declaration_id); this.identity(signature.owner_declaration_id); this.placement(signature.placement);
                for (const parameter of signature.parameters) this.parameter(parameter);
                this.type(signature.return_type); this.typeParameters(signature.type_parameters);
            }
        }
        for (const callable of [...facts.functions, ...facts.callable_values, ...facts.anonymous_callables]) this.callable(callable);
        for (const callable of facts.unresolved_methods) { this.callable(callable); this.target(callable.owner); }
        for (const value of facts.values) this.symbol(value);
        for (const namespace of facts.namespaces) { this.identity(namespace.declaration_id); this.placement(namespace.placement); }
        for (const item of facts.exports) if (item.binding.kind === 'resolved') for (const identity of item.binding.declaration_ids) this.identity(identity);
        for (const relation of facts.declaration_relations) { this.identity(relation.source_declaration_id); this.target(relation.target); this.type(relation.target_type); }
        for (const relation of facts.member_relations) { this.identity(relation.source_declaration_id); this.target(relation.target); }
        for (const call of facts.calls) { this.identity(call.source_callable_id); if (call.target_callable_id !== null) this.identity(call.target_callable_id); }
        for (const coverage of Object.values(facts.inventory)) this.coverage(coverage);
    }
    encode(sourceId: string, digest: string, facts: ExtractedFile): string {
        this.collect(facts);
        const record: Record<string, unknown> = { source_id: sourceId, texts: [sourceId, digest] };
        const limits = new Map<object, { offset: number; recursive: boolean }>();
        let offset = 2;
        for (const [name, table] of Object.entries(this.tables)) {
            table.place(offset);
            record[name] = table.values;
            limits.set(table.values, { offset, recursive: name === 'type_nodes' });
            offset += table.values.length;
        }
        record.facts = facts;
        const references = this.references;
        let limit = offset;
        return JSON.stringify(record, function (this: object, key: string, value: unknown): unknown {
            if (this === record) limit = key === 'facts' ? offset : 0;
            const table = Array.isArray(this) ? limits.get(this) : undefined;
            if (table !== undefined) limit = table.offset + (table.recursive ? Number(key) : 0);
            if (this !== record && key === 'source_id' && value === sourceId && limit >= 2) return 0;
            if (key === 'content_digest' && value === digest && limit >= 2) return 1;
            if (value !== null && typeof value === 'object') {
                const entry = references.get(value);
                if (entry !== undefined && entry.index < limit) return entry.index;
            }
            return value;
        });
    }
}

class TypeScriptExtractor {
    readonly source: ts.SourceFile;
    readonly program: ts.Program;
    readonly digest: string;
    readonly identities = new Map<ts.Node, Identity>();
    readonly names = new Map<Identity, string>();
    readonly bindingsByScope = new Map<ts.Node, Map<string, ts.Node[]>>();
    readonly membersByContainer = new Map<ts.Node, Map<string, ts.Node[]>>();
    readonly overloadsByParent = new Map<ts.Node, Map<string, Map<CallableKind, OverloadEvidence>>>();
    readonly blockSpans = new Map<ts.Block, BlockSpan>();
    readonly containers = new Set<ts.Node>();
    readonly callableNodes = new Map<CallableNode, CallableKind>();
    readonly declarationNodes = new Map<DeclarationNode, string>();
    readonly aliasTypes = new Map<ts.TypeAliasDeclaration, ts.TypeNode>();
    readonly enumOwners = new Set<ts.EnumDeclaration>();
    readonly enumBackingTypes = new Map<ts.EnumMember, SourceType>();
    readonly declarations = new Map<ts.Node, Declaration>();
    readonly callables = new Map<Identity, Callable>();
    readonly inventory: FileInventory;
    readonly methods = new Map<Identity, MethodCallable>();
    readonly observationNodes: ts.Node[] = [];
    readonly callNodes: (ts.CallExpression | ts.NewExpression)[] = [];
    readonly functions: FunctionCallable[] = [];
    readonly callableValues: ValueCallable[] = [];
    readonly anonymousCallables: AnonymousCallable[] = [];
    readonly unresolvedMethods: UnresolvedMethodCallable[] = [];
    readonly memberRelations: MemberRelation[] = [];
    readonly imports: Import[] = [];
    readonly exports: Export[] = [];
    readonly values: Value[] = [];
    readonly namespaces: Namespace[] = [];
    readonly relations: Relation[] = [];

    constructor(readonly sourceId: string, readonly filePath: string, readonly root: string, readonly content: string) {
        const extension = path.extname(filePath).toLowerCase();
        const scriptKind = extension === '.tsx' ? ScriptKind.TSX : extension === '.jsx' ? ScriptKind.JSX : extension === '.js' ? ScriptKind.JS : ScriptKind.TS;
        this.source = ts.createSourceFile(filePath, content, ts.ScriptTarget.ESNext, true, scriptKind);
        this.program = ts.createProgram([filePath], {
            allowJs: true, target: ts.ScriptTarget.ESNext, jsx: ts.JsxEmit.Preserve,
            noLib: true, noResolve: true, noEmit: true, types: [],
        }, {
            getSourceFile: name => name === filePath ? this.source : undefined,
            getDefaultLibFileName: ts.getDefaultLibFileName,
            getCurrentDirectory: () => root,
            getCanonicalFileName: name => name,
            getNewLine: () => '\n',
            useCaseSensitiveFileNames: () => true,
            fileExists: name => name === filePath,
            readFile: name => name === filePath ? content : undefined,
            writeFile: () => { throw new SourceInvariantFailure('Extraction cannot emit compiler output.'); },
        });
        const diagnostics = this.program.getSyntacticDiagnostics(this.source);
        for (const diagnostic of diagnostics) {
            if (diagnostic.start === undefined) throw new SourceInvariantFailure('TypeScript syntax diagnostic has no source position.');
            const location = this.source.getLineAndCharacterOfPosition(diagnostic.start);
            throw new SourceParseFailure(filePath, location.line + 1, location.character + 1, ts.flattenDiagnosticMessageText(diagnostic.messageText, '\n'));
        }
        this.digest = createHash('sha256').update(content).digest('hex');
        this.inventory = {
            declarations: this.coverage(), functions: this.coverage(), values: this.coverage(),
            callable_values: this.coverage(), anonymous_callables: this.coverage(), namespaces: this.coverage(),
            exports: this.coverage(), unresolved_methods: this.coverage(),
            callable_aliases: this.coverage('not_applicable'), member_relations: this.coverage(),
        };
    }

    coverage(status: 'complete' | 'not_applicable' = 'complete'): Coverage { return { status, limitations: [] }; }
    limit(family: keyof FileInventory, node: ts.Node, description: string): void {
        const coverage = this.inventory[family];
        coverage.status = 'incomplete';
        coverage.limitations.push({ kind: 'unsupported_syntax', location: { kind: 'source', start_line: this.line(node.getStart(this.source)), end_line: this.line(node.end - 1) }, description });
    }
    line(position: number): number { return this.source.getLineAndCharacterOfPosition(position).line + 1; }
    lineCount(node: ts.Node): number { return this.line(node.end - 1) - this.line(node.getStart(this.source)) + 1; }
    modifier(node: ts.Node, kind: ts.SyntaxKind): boolean { return ts.canHaveModifiers(node) && (ts.getModifiers(node)?.some(modifier => modifier.kind === kind) ?? false); }
    visibility(node: ts.Node): SymbolMetadata['visibility'] { return this.modifier(node, ts.SyntaxKind.PrivateKeyword) ? 'private' : this.modifier(node, ts.SyntaxKind.ProtectedKeyword) ? 'protected' : 'public'; }
    decorators(node: ts.Node): string[] { return ts.canHaveDecorators(node) ? (ts.getDecorators(node)?.map(decorator => decorator.expression.getText(this.source)) ?? []) : []; }
    identity(node: ts.Node): Identity {
        const identity = this.identities.get(node);
        if (identity === undefined) throw new SourceInvariantFailure(`Missing indexed declaration at ${node.getStart(this.source)}.`);
        return identity;
    }
    container(node: ts.Node): ts.Node {
        for (let parent = node.parent; parent !== undefined; parent = parent.parent) {
            if (parent === this.source || this.containers.has(parent)) return parent;
        }
        throw new SourceInvariantFailure(`Missing native scope at ${node.getStart(this.source)}.`);
    }
    aliasType(node: ts.TypeAliasDeclaration): ts.TypeNode {
        const type = this.aliasTypes.get(node);
        if (type === undefined) throw new SourceInvariantFailure(`Missing indexed alias type at ${node.getStart(this.source)}.`);
        return type;
    }
    createIdentity(node: ts.Node, family: Family, name: string, container: ts.Node): Identity {
        const parent = container === this.source ? undefined : this.identity(container);
        const identity: Identity = { source_id: this.sourceId, content_digest: this.digest, family,
            qualified_name: parent === undefined ? name : `${parent.qualified_name}.${name}`, ordinal: node.getStart(this.source) + 1 };
        this.names.set(identity, name);
        return identity;
    }
    nativeName(identity: Identity): string {
        const name = this.names.get(identity);
        if (name === undefined) throw new SourceInvariantFailure('Declaration has no indexed native name.');
        return name;
    }
    callableNode(node: ts.Node): node is CallableNode {
        switch (node.kind) {
            case ts.SyntaxKind.FunctionDeclaration:
            case ts.SyntaxKind.FunctionExpression:
            case ts.SyntaxKind.ArrowFunction:
            case ts.SyntaxKind.MethodDeclaration:
            case ts.SyntaxKind.MethodSignature:
            case ts.SyntaxKind.Constructor:
            case ts.SyntaxKind.GetAccessor:
            case ts.SyntaxKind.SetAccessor:
                return true;
            default:
                return false;
        }
    }
    index(node: ts.Node, container: ts.Node, blocks: ts.Block[]): void {
        if (node.kind <= ts.SyntaxKind.LastToken) return;
        if (ts.isBlock(node)) blocks.push(node);
        let nested = container;
        if (ts.isClassDeclaration(node) || ts.isClassExpression(node) || ts.isInterfaceDeclaration(node) || ts.isTypeAliasDeclaration(node) || ts.isEnumDeclaration(node)) {
            const kind = ts.isInterfaceDeclaration(node) ? 'interface' : ts.isTypeAliasDeclaration(node) ? 'type_alias' : ts.isEnumDeclaration(node) ? 'enum' : this.modifier(node, ts.SyntaxKind.AbstractKeyword) ? 'abstract_class' : 'class';
            const family: Family = kind === 'type_alias' ? 'type' : kind === 'enum' ? 'class' : kind;
            const name = node.name === undefined ? `<anonymous>@${node.getStart(this.source)}` : node.name.getText(this.source);
            this.identities.set(node, this.createIdentity(node, family, name, container));
            this.declarationNodes.set(node, kind);
            if (ts.isEnumDeclaration(node)) this.enumOwners.add(node);
            if (ts.isTypeAliasDeclaration(node)) {
                let type = node.type;
                while (ts.isParenthesizedTypeNode(type)) type = type.type;
                this.aliasTypes.set(node, type);
            }
            nested = node;
        } else if (ts.isModuleDeclaration(node)) {
            this.identities.set(node, this.createIdentity(node, 'namespace', node.name.text, container));
            nested = node;
        } else if (this.callableNode(node)) {
            const parent = node.parent;
            const assigned = ts.isVariableDeclaration(parent) && ts.isIdentifier(parent.name);
            const method = ts.isMethodDeclaration(node) || ts.isMethodSignature(node) || ts.isGetAccessorDeclaration(node) || ts.isSetAccessorDeclaration(node);
            const kind: CallableKind = ts.isConstructorDeclaration(node) ? 'constructor' : method ? (this.modifier(node, ts.SyntaxKind.StaticKeyword) ? 'static_method' : 'instance_method')
                : ts.isFunctionDeclaration(node) ? 'function' : assigned ? 'callable_value' : 'anonymous';
            const name = ts.isConstructorDeclaration(node) ? 'constructor' : assigned ? parent.name.getText(this.source)
                : node.name === undefined ? `<anonymous>@${node.getStart(this.source)}` : node.name.getText(this.source);
            const family: Family = kind === 'function' ? 'function' : kind === 'callable_value' ? 'value' : kind === 'anonymous' ? 'callable' : 'method';
            this.identities.set(node, this.createIdentity(node, family, name, container));
            this.callableNodes.set(node, kind);
            nested = node;
        } else if (ts.isVariableDeclaration(node) && ts.isIdentifier(node.name)) {
            if (node.initializer === undefined || !this.callableNode(node.initializer)) this.identities.set(node, this.createIdentity(node, 'value', node.name.text, container));
        }
        if (nested === node) this.containers.add(node);
        if (ts.isCallExpression(node) || ts.isNewExpression(node)) this.callNodes.push(node);
        if (nested === node || ts.isVariableDeclaration(node) || ts.isVariableStatement(node)
            || ts.isImportDeclaration(node) || ts.isExportDeclaration(node) || ts.isExportAssignment(node)
            || ts.isCallExpression(node) && (node.expression.kind === ts.SyntaxKind.ImportKeyword
                || ts.isIdentifier(node.expression) && node.expression.text === 'require')) {
            this.observationNodes.push(node);
        }
        ts.forEachChild(node, child => this.index(child, nested, blocks));
    }
    indexBlockSpans(blocks: readonly ts.Block[]): void {
        const boundaries = new Set<number>();
        for (const block of blocks) { boundaries.add(block.getStart(this.source)); boundaries.add(block.end); }
        const offsets = new Map<number, number>();
        let position = 0; let offset = 0;
        for (const boundary of [...boundaries].sort((left, right) => left - right)) {
            offset += Buffer.byteLength(this.content.slice(position, boundary));
            offsets.set(boundary, offset); position = boundary;
        }
        for (const block of blocks) this.blockSpans.set(block, {
            start_utf8_offset: this.byteOffset(offsets, block.getStart(this.source)),
            end_utf8_offset: this.byteOffset(offsets, block.end),
        });
    }
    byteOffset(offsets: ReadonlyMap<number, number>, position: number): number {
        const offset = offsets.get(position);
        if (offset === undefined) throw new SourceInvariantFailure(`Missing indexed UTF-8 boundary at ${position}.`);
        return offset;
    }
    blockSpan(block: ts.Block): BlockSpan {
        const span = this.blockSpans.get(block);
        if (span === undefined) throw new SourceInvariantFailure(`Missing indexed block span at ${block.getStart(this.source)}.`);
        return span;
    }
    placement(node: ts.Node): Placement {
        const container = this.container(node);
        const identity = container === this.source ? undefined : this.identity(container);
        const enclosing: Container = identity === undefined ? { kind: 'file' } : { kind: 'declaration', declaration_id: identity };
        let scope: Scope = enclosing;
        for (let parent = node.parent; parent !== undefined && parent !== container; parent = parent.parent) {
            if (ts.isBlock(parent) && !ts.isModuleBlock(parent)) {
                scope = { kind: 'block', container: enclosing, ...this.blockSpan(parent) };
                break;
            }
        }
        let namespace: Placement['namespace'] = { kind: 'none' };
        for (let parent: ts.Node = container; parent !== this.source; parent = this.container(parent)) {
            if (ts.isModuleDeclaration(parent)) {
                const identity = this.identity(parent);
                namespace = { kind: 'member', namespace_reference: identity.qualified_name, target: { kind: 'resolved', declaration_id: identity } };
                break;
            }
        }
        return { lexical_scope: scope, namespace };
    }
    type(node: ts.TypeNode | undefined, resultPosition = false): SourceType {
        const limitations: TypeLimitation[] = [];
        return { root: this.typeTree(node, [], limitations, resultPosition), limitations };
    }
    unsupportedType(node: ts.Node, position: number[], limitations: TypeLimitation[]): TypeTree {
        limitations.push({ node_path: position, reason: 'unsupported_syntax',
            location: { kind: 'source', start_line: this.line(node.getStart(this.source)), end_line: this.line(node.end - 1) },
            syntax: { kind: 'observed', expression: node.getText(this.source) } });
        return { form: { kind: 'unsupported' }, children: [] };
    }
    typeTarget(reference: ts.EntityName | ts.Expression): Target {
        const symbol = this.program.getTypeChecker().getSymbolAtLocation(reference);
        const declarations = symbol?.declarations;
        if (!declarations?.length) return { kind: 'unresolved', reason: 'unobserved' };
        const candidates = declarations.filter(item => ts.isClassDeclaration(item) || ts.isClassExpression(item)
            || ts.isInterfaceDeclaration(item) || ts.isTypeAliasDeclaration(item) || ts.isEnumDeclaration(item)
            || ts.isTypeParameterDeclaration(item) || ts.isImportSpecifier(item) || ts.isImportClause(item));
        if (candidates.length > 1) return { kind: 'unresolved', reason: 'ambiguous' };
        if (!candidates.length || ts.isTypeParameterDeclaration(candidates[0])) return { kind: 'unresolved', reason: 'unobserved' };
        const declaration = candidates[0];
        if (ts.isImportSpecifier(declaration) || ts.isImportClause(declaration)) return { kind: 'unresolved', reason: 'external' };
        return { kind: 'resolved', declaration_id: this.identity(declaration) };
    }
    typeTree(node: ts.TypeNode | undefined, position: number[], limitations: TypeLimitation[], resultPosition = false): TypeTree {
        if (node === undefined) return { form: { kind: 'absent' }, children: [] };
        if (ts.isParenthesizedTypeNode(node)) return this.typeTree(node.type, position, limitations, resultPosition);
        if (resultPosition && node.kind === ts.SyntaxKind.VoidKeyword) return { form: { kind: 'no_result' }, children: [] };
        if (ts.isTypeReferenceNode(node) || ts.isExpressionWithTypeArguments(node)) {
            if (this.enumOwners.size && ts.isTypeReferenceNode(node) && ts.isQualifiedName(node.typeName)) {
                const checker = this.program.getTypeChecker();
                const members = checker.getSymbolAtLocation(node.typeName.right)?.declarations;
                if (members?.some(ts.isEnumMember)) {
                    const member = members[0];
                    if (members.length !== 1 || !ts.isEnumMember(member) || !this.enumOwners.has(member.parent) || node.typeArguments !== undefined) {
                        return this.unsupportedType(node, position, limitations);
                    }
                    const owner = this.identity(member.parent);
                    return { form: { kind: 'enum_member', owner_declaration_id: owner,
                        member_declaration_id: this.propertyIdentity(member, owner) }, children: [] };
                }
                if (!members?.length) {
                    const symbol = checker.getSymbolAtLocation(node.typeName.left);
                    const owner = symbol && (symbol.flags & ts.SymbolFlags.Alias) ? checker.getAliasedSymbol(symbol) : symbol;
                    if (owner?.declarations?.some(declaration => ts.isEnumDeclaration(declaration) && this.enumOwners.has(declaration))) {
                        return this.unsupportedType(node, position, limitations);
                    }
                }
            }
            const arguments_ = node.typeArguments === undefined ? [] : node.typeArguments;
            const reference = ts.isTypeReferenceNode(node) ? node.typeName : node.expression;
            return { form: { kind: 'named', name: reference.getText(this.source), target: this.typeTarget(reference) }, children: arguments_.map((child, index) => this.typeTree(child, [...position, index], limitations)) };
        }
        if (ts.isUnionTypeNode(node) || ts.isIntersectionTypeNode(node)) return {
            form: { kind: ts.isUnionTypeNode(node) ? 'union' : 'intersection' },
            children: node.types.map((child, index) => this.typeTree(child, [...position, index], limitations)),
        };
        if (ts.isArrayTypeNode(node)) return { form: { kind: 'array' }, children: [this.typeTree(node.elementType, [...position, 0], limitations)] };
        if (ts.isTupleTypeNode(node)) {
            const first = node.elements[0];
            const rest = first !== undefined && ts.isRestTypeNode(first) ? first.type
                : first !== undefined && ts.isNamedTupleMember(first) && first.dotDotDotToken !== undefined ? first.type : undefined;
            if (node.elements.length === 1 && rest !== undefined && ts.isArrayTypeNode(rest)) {
                return { form: { kind: 'tuple', element_mode: 'repeated' },
                    children: [this.typeTree(rest.elementType, [...position, 0], limitations)] };
            }
            return { form: { kind: 'tuple', element_mode: 'fixed' }, children: node.elements.map((child, index) => {
                if (ts.isNamedTupleMember(child) && child.dotDotDotToken === undefined && child.questionToken === undefined) {
                    return this.typeTree(child.type, [...position, index], limitations);
                }
                return this.typeTree(child, [...position, index], limitations);
            }) };
        }
        if (ts.isFunctionTypeNode(node)) {
            if (node.typeParameters !== undefined && node.typeParameters.length !== 0) return this.unsupportedType(node, position, limitations);
            return { form: { kind: 'callable', parameter_mode: 'ordered', parameter_metadata: this.parameterMetadata(node.parameters) },
                children: [...node.parameters.map((parameter, index) => this.typeTree(parameter.type, [...position, index], limitations)),
                    this.typeTree(node.type, [...position, node.parameters.length], limitations, true)] };
        }
        if ([ts.SyntaxKind.StringKeyword, ts.SyntaxKind.NumberKeyword, ts.SyntaxKind.BooleanKeyword, ts.SyntaxKind.VoidKeyword,
            ts.SyntaxKind.AnyKeyword, ts.SyntaxKind.UnknownKeyword, ts.SyntaxKind.NeverKeyword, ts.SyntaxKind.ObjectKeyword,
            ts.SyntaxKind.UndefinedKeyword, ts.SyntaxKind.BigIntKeyword, ts.SyntaxKind.SymbolKeyword, ts.SyntaxKind.ThisType].includes(node.kind)
            || (ts.isLiteralTypeNode(node) && node.literal.kind === ts.SyntaxKind.NullKeyword)) {
            return { form: { kind: 'named', name: node.getText(this.source), target: { kind: 'unresolved', reason: 'unobserved' } }, children: [] };
        }
        return this.unsupportedType(node, position, limitations);
    }
    boundNames(binding: ts.BindingName): string[] {
        if (ts.isIdentifier(binding)) return [binding.text];
        return binding.elements.flatMap(element => ts.isOmittedExpression(element) ? [] : this.boundNames(element.name));
    }
    parameterMetadata(parameters: readonly ts.ParameterDeclaration[]): ParameterMetadata[] {
        let minimumArguments = 0;
        parameters.forEach((parameter, position) => {
            if (parameter.initializer === undefined && parameter.questionToken === undefined && parameter.dotDotDotToken === undefined) {
                minimumArguments = position + 1;
            }
        });
        return parameters.map((parameter, position) => ({
            kind: parameter.dotDotDotToken === undefined ? 'positional_only' : 'variadic_positional',
            binding: ts.isIdentifier(parameter.name) ? { kind: 'named', name: parameter.name.text } : { kind: 'pattern', syntax: parameter.name.getText(this.source), bound_names: this.boundNames(parameter.name) },
            default: parameter.initializer === undefined ? { kind: 'absent' } : { kind: 'authored', expression: parameter.initializer.getText(this.source) },
            is_optional: parameter.questionToken !== undefined || parameter.dotDotDotToken !== undefined
                || (parameter.initializer !== undefined && position >= minimumArguments),
            is_by_reference: false,
        }));
    }
    parameters(parameters: readonly ts.ParameterDeclaration[]): Parameter[] {
        const metadata = this.parameterMetadata(parameters);
        return parameters.map((parameter, position) => ({ ...metadata[position], type: this.type(parameter.type) }));
    }
    typeParameters(parameters: ts.NodeArray<ts.TypeParameterDeclaration> | undefined): TypeParameter[] {
        if (parameters === undefined) return [];
        return parameters.map(parameter => {
            const inward = this.modifier(parameter, ts.SyntaxKind.InKeyword);
            const outward = this.modifier(parameter, ts.SyntaxKind.OutKeyword);
            return { name: parameter.name.text, kind: 'type',
                bound_kind: parameter.constraint === undefined ? 'none' : 'upper',
                bounds: parameter.constraint === undefined ? [] : [this.type(parameter.constraint)],
                default: this.type(parameter.default),
                variance: inward && outward ? 'invariant' : inward ? 'contravariant' : outward ? 'covariant' : 'undeclared' };
        });
    }
    symbolMetadata(node: ts.Node): SymbolMetadata {
        const privateName = (ts.isPropertyDeclaration(node) || ts.isMethodDeclaration(node) || ts.isGetAccessorDeclaration(node) || ts.isSetAccessorDeclaration(node)) && ts.isPrivateIdentifier(node.name);
        const explicit = privateName || [ts.SyntaxKind.PublicKeyword, ts.SyntaxKind.ProtectedKeyword, ts.SyntaxKind.PrivateKeyword].some(kind => this.modifier(node, kind));
        return { visibility: privateName ? 'private' : this.visibility(node), visibility_origin: explicit ? 'explicit' : 'language_default',
            visibility_convention: { kind: 'absent' }, modifiers: this.modifier(node, ts.SyntaxKind.ReadonlyKeyword) ? ['readonly'] : [] };
    }
    overload(node: CallableNode, kind: CallableKind, name: string, placement: Placement): Overload {
        if (!this.overloadCandidate(node)) return { membership_kind: 'standalone' };
        if (!ts.isFunctionDeclaration(node)) {
            const container = this.container(node);
            const owner = this.identities.get(container);
            const directMember = node.parent === container || (ts.isTypeAliasDeclaration(container) && node.parent === this.aliasType(container));
            if (!directMember || owner === undefined || !['class', 'abstract_class', 'interface', 'type'].includes(owner.family)) return { membership_kind: 'standalone' };
        }
        const names = this.overloadsByParent.get(node.parent);
        if (names === undefined) throw new SourceInvariantFailure('Callable overload parent was not indexed.');
        const kinds = names.get(name);
        if (kinds === undefined) throw new SourceInvariantFailure('Callable overload name was not indexed.');
        const evidence = kinds.get(kind);
        if (evidence === undefined) throw new SourceInvariantFailure('Callable overload kind was not indexed.');
        if (evidence.declarations === 0 || evidence.declarations + evidence.bodies < 2 || evidence.bodies > 1) return { membership_kind: 'standalone' };
        return { membership_kind: 'group', source_id: this.sourceId, content_digest: this.digest, placement, name, callable_kind: kind };
    }
    overloadCandidate(node: ts.Node): node is ts.FunctionDeclaration | ts.MethodDeclaration | ts.MethodSignature | ts.ConstructorDeclaration {
        return ts.isFunctionDeclaration(node) || ts.isMethodDeclaration(node) || ts.isMethodSignature(node) || ts.isConstructorDeclaration(node);
    }
    bindingScope(node: ts.Node): ts.Node {
        let current = node.parent;
        if ((ts.isFunctionExpression(node) || ts.isArrowFunction(node)) && ts.isVariableDeclaration(current)) current = current.parent;
        const variable = ts.isVariableDeclaration(node) ? node :
            (ts.isFunctionExpression(node) || ts.isArrowFunction(node)) && ts.isVariableDeclaration(node.parent) ? node.parent : undefined;
        const hoisted = variable !== undefined && ts.isVariableDeclarationList(variable.parent) && (variable.parent.flags & ts.NodeFlags.BlockScoped) === 0;
        while (current !== this.source) {
            if (this.containers.has(current) && !ts.isEnumDeclaration(current)) return current;
            if (!hoisted && (ts.isBlock(current) || ts.isModuleBlock(current))) return current;
            current = current.parent;
        }
        return this.source;
    }
    indexBindings(): void {
        for (const [node, identity] of this.identities) {
            const name = this.nativeName(identity);
            this.indexBinding(this.bindingsByScope, this.bindingScope(node), name, node);
            this.indexBinding(this.membersByContainer, this.container(node), name, node);
            this.indexOverload(node, name);
        }
    }
    indexOverload(node: ts.Node, name: string): void {
        if (!this.overloadCandidate(node)) return;
        const kind = this.callableNodes.get(node);
        if (kind === undefined) throw new SourceInvariantFailure('Callable overload candidate was not indexed.');
        let names = this.overloadsByParent.get(node.parent);
        if (names === undefined) { names = new Map<string, Map<CallableKind, OverloadEvidence>>(); this.overloadsByParent.set(node.parent, names); }
        let kinds = names.get(name);
        if (kinds === undefined) { kinds = new Map<CallableKind, OverloadEvidence>(); names.set(name, kinds); }
        let evidence = kinds.get(kind);
        if (evidence === undefined) { evidence = { declarations: 0, bodies: 0 }; kinds.set(kind, evidence); }
        if (ts.isMethodSignature(node) || node.body === undefined) evidence.declarations++;
        else evidence.bodies++;
    }
    indexBinding(index: Map<ts.Node, Map<string, ts.Node[]>>, scope: ts.Node, name: string, node: ts.Node): void {
        let names = index.get(scope);
        if (names === undefined) { names = new Map<string, ts.Node[]>(); index.set(scope, names); }
        let nodes = names.get(name);
        if (nodes === undefined) { nodes = []; names.set(name, nodes); }
        nodes.push(node);
    }
    bindings(reference: string, node: ts.Node): Identity[] {
        const parts = reference.split('.');
        let scope = this.bindingScope(node);
        const memberLookup = parts[0] === 'this';
        if (memberLookup) {
            for (let parent = node.parent; parent !== this.source; parent = parent.parent) {
                if (ts.isFunctionDeclaration(parent) || ts.isFunctionExpression(parent)) return [];
                if ((ts.isMethodDeclaration(parent) || ts.isGetAccessorDeclaration(parent) || ts.isSetAccessorDeclaration(parent)) && ts.isObjectLiteralExpression(parent.parent)) return [];
                if (ts.isClassDeclaration(parent) || ts.isClassExpression(parent)) break;
            }
            while (scope !== this.source && !ts.isClassDeclaration(scope) && !ts.isClassExpression(scope)) scope = this.bindingScope(scope);
            if (scope === this.source) return [];
            parts.shift();
        }
        let matches: ts.Node[] = [];
        while (true) {
            const candidates = this.bindingsByScope.get(scope)?.get(parts[0]) ?? [];
            matches = memberLookup ? candidates : candidates.filter(declaration => this.identity(declaration).family !== 'method');
            if (matches.length || scope === this.source) break;
            if (this.callableNode(scope) && scope.parameters.some(parameter => parameter.name.getText(this.source) === parts[0])) return [];
            scope = this.bindingScope(scope);
        }
        for (const part of parts.slice(1)) {
            if (matches.length !== 1) return [];
            const parent = matches[0];
            matches = this.membersByContainer.get(parent)?.get(part) ?? [];
        }
        return matches.map(node => this.identity(node));
    }
    resolve(reference: string, node: ts.Node): Target {
        const matches = this.bindings(reference, node);
        if (matches.length === 1) return { kind: 'resolved', declaration_id: matches[0] };
        return { kind: 'unresolved', reason: matches.length ? 'ambiguous' : 'unobserved' };
    }
    emitCallable(node: CallableNode, kind: CallableKind): Callable {
        const identity = this.identity(node);
        const name = this.nativeName(identity);
        const placement = this.placement(node);
        const fact: Callable = { declaration_id: identity, source_id: this.sourceId, name, qualified_name: identity.qualified_name, kind,
            ...this.symbolMetadata(node), declaration_annotations: this.decorators(node),
            line_start: this.line(node.getStart(this.source)), line_end: this.line(node.end - 1), line_count: this.lineCount(node),
            parameters: this.parameters(node.parameters), return_type: this.type(node.type, kind !== 'constructor'), type_parameters: this.typeParameters(node.typeParameters),
            role: ts.isMethodSignature(node) || node.body === undefined ? 'declaration' : 'body',
            overload: this.overload(node, kind, name, placement), decorators: this.decorators(node), docstring: '', placement };
        if (kind === 'function') {
            const callable: FunctionCallable = { ...fact, kind };
            this.functions.push(callable); return callable;
        }
        if (kind === 'anonymous') {
            const callable: AnonymousCallable = { ...fact, kind };
            this.anonymousCallables.push(callable); return callable;
        }
        if (kind === 'callable_value') {
            if (!ts.isVariableDeclaration(node.parent)) throw new SourceInvariantFailure('Callable value has no variable declaration.');
            const callable: ValueCallable = { ...fact, kind, declaration_kind: this.valueDeclarationKind(node.parent),
                value_kind: 'value_callable', scope: this.container(node) === this.source ? 'module' : 'local' };
            this.callableValues.push(callable); return callable;
        }
        const container = this.container(node);
        const owner = this.identities.get(container);
        const directMember = node.parent === container || (ts.isTypeAliasDeclaration(container) && node.parent === this.aliasType(container));
        if (directMember && owner !== undefined && ['class', 'abstract_class', 'interface', 'type'].includes(owner.family)) {
            const callable: MethodCallable = { ...fact, kind, owner_declaration_id: owner };
            this.methods.set(identity, callable); return callable;
        }
        const callable: UnresolvedMethodCallable = { ...fact, kind, owner: { kind: 'unresolved', reason: 'dynamic' }, receiver_reference: node.parent.getText(this.source) };
        this.unresolvedMethods.push(callable);
        if (ts.isGetAccessorDeclaration(node) || ts.isSetAccessorDeclaration(node)) this.limit('member_relations', node, 'Accessor has no exact represented property owner.');
        return callable;
    }
    valueDeclarationKind(node: ts.VariableDeclaration): 'constant' | 'assignment' {
        return ts.isVariableDeclarationList(node.parent) && (node.parent.flags & ts.NodeFlags.Const) !== 0 ? 'constant' : 'assignment';
    }
    enumBackingType(node: ts.EnumMember): SourceType {
        const cached = this.enumBackingTypes.get(node);
        if (cached !== undefined) return cached;
        let previous = this.namedType('number', { kind: 'unresolved', reason: 'unobserved' });
        for (const member of node.parent.members) {
            previous = this.readEnumBackingType(member, previous);
            this.enumBackingTypes.set(member, previous);
        }
        const observed = this.enumBackingTypes.get(node);
        if (observed === undefined) throw new SourceInvariantFailure('Enum member is absent from its declaration.');
        return observed;
    }
    readEnumBackingType(node: ts.EnumMember, previous: SourceType): SourceType {
        const value = node.initializer;
        if (value !== undefined) {
            if (ts.isStringLiteral(value) || ts.isNoSubstitutionTemplateLiteral(value)) return this.namedType('string', { kind: 'unresolved', reason: 'unobserved' });
            if (ts.isNumericLiteral(value) || (ts.isPrefixUnaryExpression(value)
                && (value.operator === ts.SyntaxKind.PlusToken || value.operator === ts.SyntaxKind.MinusToken)
                && ts.isNumericLiteral(value.operand))) return this.namedType('number', { kind: 'unresolved', reason: 'unobserved' });
        } else if (previous.root.form.kind === 'named' && previous.root.form.name === 'number') {
            return previous;
        }
        const limitations: TypeLimitation[] = [];
        return { root: this.unsupportedType(value === undefined ? node : value, [], limitations), limitations };
    }
    namedType(name: string, target: Target): SourceType { return { root: { form: { kind: 'named', name, target }, children: [] }, limitations: [] }; }
    propertyType(node: ts.PropertyDeclaration | ts.PropertySignature | ts.GetAccessorDeclaration | ts.SetAccessorDeclaration | ts.ParameterDeclaration | ts.EnumMember): SourceType {
        if (ts.isEnumMember(node)) return this.type(undefined);
        if (ts.isGetAccessorDeclaration(node) || ts.isSetAccessorDeclaration(node)) {
            const callable = this.callables.get(this.identity(node));
            if (callable === undefined) throw new SourceInvariantFailure('Accessor callable was not emitted.');
            if (ts.isGetAccessorDeclaration(node)) {
                return callable.return_type.root.form.kind === 'no_result' ? this.type(node.type) : callable.return_type;
            }
            const parameter = callable.parameters[0];
            if (parameter !== undefined) return parameter.type;
            const limitations: TypeLimitation[] = [];
            return { root: this.unsupportedType(node, [], limitations), limitations };
        }
        return this.type(node.type);
    }
    assignedValue(node: ts.PropertyDeclaration | ts.PropertySignature | ts.GetAccessorDeclaration | ts.SetAccessorDeclaration | ts.ParameterDeclaration | ts.EnumMember): AssignedValue {
        if (ts.isPropertyDeclaration(node) || ts.isParameter(node) || ts.isEnumMember(node)) {
            if (node.initializer !== undefined) return { kind: 'unresolved', expression: node.initializer.getText(this.source), reference: '' };
        }
        return { kind: 'unassigned', expression: '', reference: '' };
    }
    propertyIdentity(node: ts.NamedDeclaration, owner: Identity): Identity {
        if (node.name === undefined) throw new SourceInvariantFailure('Property declaration requires a native name.');
        return { ...owner, family: 'property', qualified_name: `${owner.qualified_name}.${node.name.getText(this.source)}`, ordinal: node.getStart(this.source) + 1 };
    }
    emitProperty(node: ts.PropertyDeclaration | ts.PropertySignature | ts.GetAccessorDeclaration | ts.SetAccessorDeclaration | ts.ParameterDeclaration | ts.EnumMember, owner: Declaration): Property {
        const name = node.name.getText(this.source);
        const identity = this.propertyIdentity(node, owner.declaration_id);
        const optional = (ts.isPropertyDeclaration(node) || ts.isPropertySignature(node) || ts.isParameter(node)) && node.questionToken !== undefined;
        const placement = this.placement(node);
        return { declaration_id: identity, owner_declaration_id: owner.declaration_id, name, type: ts.isEnumMember(node) ? this.namedType(owner.name, { kind: 'resolved', declaration_id: owner.declaration_id }) : this.propertyType(node),
            payload: ts.isEnumMember(node) ? { kind: 'enum_member', backing_type: this.enumBackingType(node) } : { kind: 'ordinary' }, is_optional: optional,
            ...this.symbolMetadata(node), member_kind: this.modifier(node, ts.SyntaxKind.StaticKeyword) || ts.isEnumMember(node) ? 'static' : 'instance', placement,
            origins: [{ kind: ts.isParameter(node) ? 'promoted_parameter' : ts.isEnumMember(node) ? 'enum_member'
                : ts.isGetAccessorDeclaration(node) || ts.isSetAccessorDeclaration(node) ? 'accessor' : 'field',
                placement, line_start: this.line(node.getStart(this.source)), line_end: this.line(node.end - 1) }],
            assigned_values: [this.assignedValue(node)] };
    }
    retainProperty(node: ts.PropertyDeclaration | ts.PropertySignature | ts.GetAccessorDeclaration | ts.SetAccessorDeclaration | ts.ParameterDeclaration | ts.EnumMember,
                   owner: Declaration, properties: Map<string, Property>): void {
        const incoming = this.emitProperty(node, owner);
        const key = JSON.stringify([incoming.name, incoming.member_kind]);
        const existing = properties.get(key);
        let property: Property;
        if (existing === undefined) { property = incoming; properties.set(key, property); owner.properties.push(property); }
        else {
            property = existing;
            property.origins.push(...incoming.origins);
            property.assigned_values.push(...incoming.assigned_values);
            property.is_optional = property.is_optional || incoming.is_optional;
            property.modifiers = [...new Set([...property.modifiers, ...incoming.modifiers])];
            if (property.type.root.form.kind === 'absent') property.type = incoming.type;
        }
        if (ts.isGetAccessorDeclaration(node) || ts.isSetAccessorDeclaration(node)) this.memberRelations.push({
            source_declaration_id: this.identity(node), kind: ts.isGetAccessorDeclaration(node) ? 'getter_of' : 'setter_of',
            target: { kind: 'resolved', declaration_id: property.declaration_id },
        });
    }
    declarationTypeParameters(node: DeclarationNode): TypeParameter[] {
        return ts.isEnumDeclaration(node) ? [] : this.typeParameters(node.typeParameters);
    }
    emitDeclaration(node: DeclarationNode, kind: string): Declaration {
        const identity = this.identity(node);
        const fact: Declaration = { declaration_id: identity, kind, name: node.name === undefined ? identity.qualified_name : node.name.getText(this.source),
            ...this.symbolMetadata(node), declaration_annotations: this.decorators(node), line_count: this.lineCount(node),
            methods: [], abstract_methods: [], properties: [], signatures: [], type_parameters: this.declarationTypeParameters(node),
            payload: { kind: 'ordinary' }, placement: this.placement(node),
            inventory: { methods: this.coverage(), abstract_methods: this.coverage(), properties: this.coverage(), signatures: this.coverage() } };
        let members: readonly ts.Node[];
        if (ts.isTypeAliasDeclaration(node)) {
            const type = this.aliasType(node);
            if (ts.isTypeLiteralNode(type)) { fact.payload = { kind: 'object_alias' }; members = type.members; }
            else if (ts.isFunctionTypeNode(type) || ts.isConstructorTypeNode(type)) {
                fact.payload = { kind: 'signature_alias' }; members = [];
                fact.signatures.push(this.emitSignature(type, ts.isFunctionTypeNode(type) ? 'call' : 'construct', node));
            } else { fact.payload = { kind: 'alias', target: this.type(type) }; members = []; }
        } else members = node.members;
        const properties = new Map<string, Property>();
        for (const member of members) {
            const identity = this.identities.get(member);
            if (identity !== undefined) {
                const callable = this.methods.get(identity);
                if (callable !== undefined) {
                    if (ts.isMethodSignature(member) || this.modifier(member, ts.SyntaxKind.AbstractKeyword)) fact.abstract_methods.push(callable);
                    else fact.methods.push(callable);
                }
            }
            if (ts.isPropertyDeclaration(member) || ts.isPropertySignature(member) || ts.isGetAccessorDeclaration(member) || ts.isSetAccessorDeclaration(member) || ts.isEnumMember(member)) this.retainProperty(member, fact, properties);
            if (ts.isConstructorDeclaration(member)) for (const parameter of member.parameters) {
                if ([ts.SyntaxKind.PublicKeyword, ts.SyntaxKind.ProtectedKeyword, ts.SyntaxKind.PrivateKeyword, ts.SyntaxKind.ReadonlyKeyword].some(kind => this.modifier(parameter, kind))) this.retainProperty(parameter, fact, properties);
            }
            if (ts.isCallSignatureDeclaration(member) || ts.isConstructSignatureDeclaration(member) || ts.isIndexSignatureDeclaration(member)) fact.signatures.push(this.emitSignature(member, ts.isCallSignatureDeclaration(member) ? 'call' : ts.isConstructSignatureDeclaration(member) ? 'construct' : 'index', node));
        }
        if (ts.isClassDeclaration(node) || ts.isClassExpression(node) || ts.isInterfaceDeclaration(node)) for (const clause of node.heritageClauses === undefined ? [] : node.heritageClauses) for (const type of clause.types) {
            const reference = type.expression.getText(this.source);
            const target_type = this.type(type);
            const form = target_type.root.form;
            const target = form.kind === 'named' ? form.target : this.resolve(reference, node);
            this.relations.push({ source_declaration_id: identity, kind: clause.token === ts.SyntaxKind.ExtendsKeyword ? 'extends' : 'implements', target_reference: reference, target, target_type });
        }
        return fact;
    }
    emitSignature(node: SignatureNode, kind: Signature['kind'], owner: DeclarationNode): Signature {
        return { declaration_id: this.createIdentity(node, 'signature', `<${kind}@${node.getStart(this.source)}>`, owner),
            owner_declaration_id: this.identity(owner), kind, parameters: this.parameters(node.parameters), return_type: this.type(node.type, kind === 'call'),
            type_parameters: this.typeParameters(node.typeParameters), line_start: this.line(node.getStart(this.source)),
            line_end: this.line(node.end - 1), placement: this.placement(node) };
    }
    normalized(specifier: string): string {
        return specifier.startsWith('.') ? path.relative(this.root, path.resolve(path.dirname(this.filePath), specifier)).split(path.sep).join('/').replace(/\.[^/.]+$/, '') : specifier;
    }
    export(name: string, local: string, node: ts.Node, specifier = '', isDefault = false, bindingNode: ts.Node = node): void {
        const reexport = specifier !== '';
        while (ts.isParenthesizedExpression(bindingNode) || ts.isAsExpression(bindingNode) || ts.isTypeAssertionExpression(bindingNode)
            || ts.isNonNullExpression(bindingNode) || ts.isSatisfiesExpression(bindingNode)) bindingNode = bindingNode.expression;
        const references = this.bindings(bindingNode === node ? local : bindingNode.getText(this.source), node);
        const own = this.identities.get(bindingNode);
        const binding: Export['binding'] = reexport ? { kind: 'unresolved', reason: 'external' } : own !== undefined ? { kind: 'resolved', declaration_ids: [own] }
            : references.length ? { kind: 'resolved', declaration_ids: references } : { kind: 'unresolved', reason: 'unobserved' };
        const family = binding.kind === 'resolved' ? binding.declaration_ids[0].family : 'unknown';
        this.exports.push({ name, local_name: local, kind: family === 'namespace' ? 'module' : family === 'callable' || family === 'method' || family === 'property' ? 'unknown' : family,
            crossing_type: 'symbol', path: specifier, is_relative: specifier.startsWith('.'), normalized_path: this.normalized(specifier), is_reexport: reexport, is_default: isDefault, is_aliased: name !== local, statement_id: node.getStart(this.source) + 1, binding });
    }
    importedSymbol(name: string, alias: string, isDefault: boolean, isNamespace: boolean, isStar: boolean): Import['imported_symbols'][number] {
        return { name, alias, is_aliased: name !== alias, is_default: isDefault, is_namespace: isNamespace, is_star: isStar };
    }
    addImport(specifier: string, symbols: Import['imported_symbols'], node: ts.Node): void {
        const module = symbols.length === 0;
        if (module) symbols.push(this.importedSymbol('*', '*', false, false, true));
        const normalized = this.normalized(specifier);
        this.imports.push({ path: specifier, is_relative: specifier.startsWith('.'), normalized_path: normalized,
            imported_name: symbols[0].alias, is_aliased: symbols.some(symbol => symbol.is_aliased), crossing_type: module ? 'module' : 'symbol',
            file_barrier_crossed: true, statement_id: node.getStart(this.source) + 1, join_key: normalized, uses_joined_import: symbols.length > 1, imported_symbols: symbols });
    }
    moduleSpecifier(node: ts.Expression): string {
        if (ts.isStringLiteral(node)) return node.text;
        const location = this.source.getLineAndCharacterOfPosition(node.getStart(this.source));
        throw new SourceParseFailure(this.filePath, location.line + 1, location.character + 1, 'Module specifier must be a string literal.');
    }
    observe(node: ts.Node): void {
        if (ts.isModuleDeclaration(node)) this.namespaces.push({ kind: ts.isStringLiteral(node.name) ? 'module' : 'namespace', declaration_id: this.identity(node), placement: this.placement(node) });
        if (ts.isImportDeclaration(node)) {
            const specifier = this.moduleSpecifier(node.moduleSpecifier);
            const symbols: Import['imported_symbols'] = [];
            const clause = node.importClause;
            if (clause?.name !== undefined) symbols.push(this.importedSymbol('default', clause.name.text, true, false, false));
            const bindings = clause?.namedBindings;
            if (bindings !== undefined) {
                if (ts.isNamespaceImport(bindings)) symbols.push(this.importedSymbol('*', bindings.name.text, false, true, true));
                else for (const item of bindings.elements) symbols.push(this.importedSymbol(item.propertyName?.text ?? item.name.text, item.name.text, false, false, false));
            }
            this.addImport(specifier, symbols, node);
        }
        if (ts.isCallExpression(node)) {
            const specifier = node.arguments[0];
            if (specifier !== undefined && ts.isStringLiteral(specifier)) this.addImport(specifier.text, [], node);
        }
        if (ts.isVariableDeclaration(node)) {
            if (!ts.isIdentifier(node.name)) {
                this.limit('values', node, 'Destructured value bindings are not represented.');
                this.limit('callable_values', node, 'Destructured bindings cannot be tied to an exact callable value.');
            }
            else if (this.identities.has(node)) {
                const value: Value = { declaration_id: this.identity(node), name: node.name.text, ...this.symbolMetadata(node), line_count: this.lineCount(node), declaration_kind: this.valueDeclarationKind(node),
                    value_kind: node.initializer === undefined ? 'value_unknown' : ts.isClassExpression(node.initializer) ? 'value_class' : ts.isObjectLiteralExpression(node.initializer) ? 'value_object' : ts.isLiteralExpression(node.initializer) ? 'value_literal' : 'value_unknown',
                    scope: this.container(node) === this.source ? 'module' : 'local', placement: this.placement(node) };
                this.values.push(value);
            }
        }
        if (this.modifier(node, ts.SyntaxKind.ExportKeyword) && this.identities.has(node)) {
            const identity = this.identity(node); const name = this.nativeName(identity);
            this.export(this.modifier(node, ts.SyntaxKind.DefaultKeyword) ? 'default' : name, name, node, '', this.modifier(node, ts.SyntaxKind.DefaultKeyword));
        }
        if (ts.isVariableStatement(node) && this.modifier(node, ts.SyntaxKind.ExportKeyword)) for (const declaration of node.declarationList.declarations) {
            if (ts.isIdentifier(declaration.name)) {
                const binding = declaration.initializer !== undefined && this.callableNode(declaration.initializer) ? declaration.initializer : declaration;
                this.export(declaration.name.text, declaration.name.text, binding);
            }
        }
        if (ts.isExportDeclaration(node)) {
            const module = node.moduleSpecifier === undefined ? '' : this.moduleSpecifier(node.moduleSpecifier);
            if (node.exportClause === undefined) { this.export('*', '*', node, module); this.limit('exports', node, 'Wildcard export bindings require the external module inventory.'); }
            else if (ts.isNamespaceExport(node.exportClause)) this.export(node.exportClause.name.text, '*', node, module);
            else for (const element of node.exportClause.elements) this.export(element.name.text, element.propertyName?.text ?? element.name.text, node, module);
        }
        if (ts.isExportAssignment(node)) this.export(node.isExportEquals ? 'export=' : 'default', node.expression.getText(this.source), node, '', !node.isExportEquals, node.expression);
    }
    calls(): Call[] {
        const result: Call[] = []; const ordinals = new Map<ts.Node, number>();
        const constructors = new Map<Identity, MethodCallable[]>();
        for (const method of this.methods.values()) if (method.kind === 'constructor') {
            const entries = constructors.get(method.owner_declaration_id);
            if (entries === undefined) constructors.set(method.owner_declaration_id, [method]);
            else entries.push(method);
        }
        for (const node of this.callNodes) {
            let owner = this.container(node);
            while (owner !== this.source && !this.callables.has(this.identity(owner))) owner = this.container(owner);
            const source = owner === this.source ? undefined : this.callables.get(this.identity(owner));
            if (source !== undefined) {
                const expression = node.expression.getText(this.source);
                const target = this.resolve(expression, node);
                const callable = target.kind === 'resolved' ? this.callables.get(target.declaration_id) : undefined;
                let candidates = callable === undefined ? [] : [callable];
                if (ts.isNewExpression(node) && target.kind === 'resolved') candidates = constructors.get(target.declaration_id) ?? [];
                const ordinal = (ordinals.get(owner) ?? 0) + 1; ordinals.set(owner, ordinal);
                result.push({ source_callable_id: source.declaration_id, ordinal, target_callable_id: candidates.length === 1 ? candidates[0].declaration_id : null,
                    source_id: this.sourceId, line: this.line(node.getStart(this.source)), expression, resolution: candidates.length === 1 ? 'resolved' : ts.isIdentifier(node.expression) || ts.isPropertyAccessExpression(node.expression) ? 'unresolved' : 'dynamic', target_name: expression.slice(expression.lastIndexOf('.') + 1) });
            }
        }
        return result;
    }
    extract(): ExtractedFile {
        const blocks: ts.Block[] = [];
        this.index(this.source, this.source, blocks);
        this.indexBlockSpans(blocks);
        this.indexBindings();
        for (const [node, kind] of this.callableNodes) this.callables.set(this.identity(node), this.emitCallable(node, kind));
        for (const [node, kind] of this.declarationNodes) this.declarations.set(node, this.emitDeclaration(node, kind));
        for (const node of this.observationNodes) this.observe(node);
        const lines = this.content.split(/\r\n|[\r\n\u2028\u2029]/);
        let codeLines = 0;
        for (const line of lines) {
            const text = line.trimStart();
            if (text !== '' && !text.startsWith('//')) codeLines++;
        }
        return { imports: this.imports, exports: this.exports, namespaces: this.namespaces, declarations: [...this.declarations.values()], functions: this.functions, values: this.values,
            callable_values: this.callableValues, anonymous_callables: this.anonymousCallables, unresolved_methods: this.unresolvedMethods, callable_aliases: [], member_relations: this.memberRelations, calls: this.calls(), declaration_relations: this.relations, inventory: this.inventory,
            line_count: lines.length, code_line_count: codeLines, public_symbol_count: new Set(this.exports.filter(item => !item.is_reexport).map(item => item.name)).size };
    }
}

class Script {
    readInput(): Map<string, string> {
        const document: unknown = JSON.parse(fs.readFileSync(0, 'utf8'));
        if (document === null || typeof document !== 'object' || Array.isArray(document)) throw new InputContractFailure('Expected a source-id to path object.');
        const inputs = new Map<string, string>();
        for (const [id, file] of Object.entries(document)) {
            if (typeof file !== 'string') throw new InputContractFailure('Source paths must be strings.');
            inputs.set(id, file);
        }
        return inputs;
    }
    async run(): Promise<void> {
        const batch = process.argv[2] === '--batch';
        const root = path.resolve(process.argv[3] ?? process.cwd());
        const file = process.argv[2];
        if (file === undefined) throw new InputContractFailure('Expected a source path or --batch.');
        const inputs = batch ? this.readInput() : new Map([[path.relative(root, path.resolve(file)).replace(/\.[^/.]+$/, ''), file]]);
        for (const [id, file] of inputs) {
            const extractor = new TypeScriptExtractor(id, path.resolve(file), root, fs.readFileSync(file, 'utf8'));
            const result = extractor.extract();
            if (batch) {
                if (!process.stdout.write(new NativeSourceRecord().encode(id, extractor.digest, result) + '\n')) await once(process.stdout, 'drain');
            } else console.log(JSON.stringify(result));
        }
    }
}
new Script().run().catch((error: unknown): void => {
    if (error instanceof SourceParseFailure) console.error(`modwire-error:${JSON.stringify({ code: 'source_parse', language: 'typescript', path: error.sourcePath, line: error.line, column: error.column, diagnostic: error.diagnostic })}`);
    else console.error(error);
    process.exitCode = 1;
});
