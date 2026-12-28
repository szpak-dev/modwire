#!/usr/bin/env php
<?php

declare(strict_types=1);

require __DIR__ . '/vendor/autoload.php';

use PhpParser\Error;
use PhpParser\Node;
use PhpParser\Node\Arg;
use PhpParser\Node\Expr;
use PhpParser\Node\Name;
use PhpParser\Node\Param;
use PhpParser\Node\Stmt;
use PhpParser\ParserFactory;
use PhpParser\Parser;
use PhpParser\PrettyPrinter\Standard;

function line_count_for_content(string $content): int {
    return max(1, substr_count($content, "\n") + 1);
}

function code_line_count_for_content(string $content): int {
    $count = 0;
    foreach (explode("\n", $content) as $line) {
        $trimmed = trim($line);
        if (
            $trimmed !== ''
            && !str_starts_with($trimmed, '//')
            && !str_starts_with($trimmed, '#')
            && !str_starts_with($trimmed, '/*')
            && !str_starts_with($trimmed, '*')
        ) {
            $count++;
        }
    }
    return $count;
}

function source_id_for_path(string $path, string $sourcesRoot): string {
    $normalizedPath = str_replace('\\', '/', realpath($path) ?: $path);
    $normalizedRoot = rtrim(str_replace('\\', '/', realpath($sourcesRoot) ?: $sourcesRoot), '/');
    if ($normalizedRoot !== '' && str_starts_with($normalizedPath, $normalizedRoot . '/')) {
        $normalizedPath = substr($normalizedPath, strlen($normalizedRoot) + 1);
    }
    return trim(preg_replace('/\.php$/', '', $normalizedPath), '/');
}

function line_span(Node $node): int {
    return max(1, $node->getEndLine() - $node->getStartLine() + 1);
}

function declaration_ordinal(Node $node): int {
    return $node->getStartFilePos() + 1;
}

function visibility_intent(string $name, string $visibility): string {
    $magicMethods = [
        '__call', '__callStatic', '__clone', '__construct', '__debugInfo', '__destruct',
        '__get', '__invoke', '__isset', '__serialize', '__set', '__set_state', '__sleep',
        '__toString', '__unserialize', '__unset', '__wakeup',
    ];
    if (in_array($name, $magicMethods, true)) {
        return $visibility;
    }
    if (str_starts_with($name, '__')) {
        return 'private';
    }
    if (str_starts_with($name, '_')) {
        return 'protected';
    }
    return $visibility;
}

function node_name(Node|Name|string|null $node): string {
    if ($node instanceof Name) {
        return $node->toString();
    }
    if ($node instanceof Node\Identifier || $node instanceof Node\VarLikeIdentifier) {
        return $node->toString();
    }
    if (is_string($node)) {
        return $node;
    }
    return '';
}

function var_name(Expr $expr): string {
    return $expr instanceof Expr\Variable && is_string($expr->name) ? $expr->name : '';
}

function normalize_import_path(string $value): string {
    return trim(str_replace('\\', '/', $value), '/ ');
}

function import_parent_path(string $value): string {
    $parts = explode('/', normalize_import_path($value));
    array_pop($parts);
    return implode('/', $parts);
}

function imported_symbol_name(string $path): string {
    $parts = explode('/', normalize_import_path($path));
    return end($parts) ?: '';
}

function walk_nodes(Node|array $nodes, callable $callback, array $parents = []): void {
    if (is_array($nodes)) {
        foreach ($nodes as $node) {
            if ($node instanceof Node) walk_nodes($node, $callback, $parents);
        }
        return;
    }
    $callback($nodes, $parents);
    $parents[] = $nodes;
    foreach ($nodes->getSubNodeNames() as $name) {
        $child = $nodes->{$name};
        if ($child instanceof Node || is_array($child)) walk_nodes($child, $callback, $parents);
    }
}

function nearest_parent(array $parents, string ...$classes): ?Node {
    for ($index = count($parents) - 1; $index >= 0; $index--) {
        foreach ($classes as $class) {
            if ($parents[$index] instanceof $class) {
                return $parents[$index];
            }
        }
    }
    return null;
}

function function_parent(array $parents): ?Node {
    return nearest_parent(
        $parents,
        Stmt\ClassMethod::class,
        Stmt\Function_::class,
        Expr\Closure::class,
        Expr\ArrowFunction::class,
    );
}

function member_visibility(Stmt\ClassMethod|Stmt\Property|Stmt\ClassConst $node): string {
    if ($node->isPrivate()) {
        return 'private';
    }
    if ($node->isProtected()) {
        return 'protected';
    }
    return 'public';
}

function parameter_visibility(Param $param): string {
    if (($param->flags & Stmt\Class_::MODIFIER_PRIVATE) !== 0) {
        return 'private';
    }
    if (($param->flags & Stmt\Class_::MODIFIER_PROTECTED) !== 0) {
        return 'protected';
    }
    return 'public';
}

function type_annotation(Node|Name|string|null $type): string {
    if ($type instanceof Node\NullableType) {
        return '?' . type_annotation($type->type);
    }
    if ($type instanceof Node\UnionType) {
        return implode('|', array_map(
            fn (Node $item): string => $item instanceof Node\IntersectionType
                ? '(' . type_annotation($item) . ')'
                : type_annotation($item),
            $type->types
        ));
    }
    if ($type instanceof Node\IntersectionType) {
        return implode('&', array_map(type_annotation(...), $type->types));
    }
    if ($type instanceof Name) {
        return $type->toCodeString();
    }
    return node_name($type);
}

final class PhpSourceTypeReader {
    private ?NativeValueReference $absent = null;
    public function __construct(private readonly NativeSourceRecord $record, private readonly string $content, private readonly array $classes) {}

    public function read(?Node $type): NativeValueReference {
        if ($type === null && $this->absent !== null) return $this->absent;
        $limitations = [];
        $root = $this->node($type, [], $limitations);
        $value = $this->record->value('types', ['root' => $root, 'limitations' => $limitations]);
        if ($type === null) $this->absent = $value;
        return $value;
    }

    public function relation(NativeValueReference $identity, string $kind, Name $target): array {
        $type = $this->read($target);
        $form = $type['root']['form'];
        return ['source_declaration_id' => $identity, 'kind' => $kind, 'target_reference' => $form['name'],
            'target_type' => $type, 'target' => $form['target']];
    }

    private function binding(Node $type): NativeValueReference {
        if ($type instanceof Node\Identifier) return $this->record->value('targets', ['kind' => 'unresolved', 'reason' => 'unobserved']);
        $resolved = $type->getAttribute('resolvedName');
        if (!$resolved instanceof Name || $resolved->isSpecialClassName()) {
            return $this->record->value('targets', ['kind' => 'unresolved', 'reason' => 'dynamic']);
        }
        $name = strtolower($resolved->toString());
        if (!isset($this->classes[$name])) return $this->record->value('targets', ['kind' => 'unresolved', 'reason' => 'external']);
        $matches = $this->classes[$name];
        if (count($matches) !== 1) return $this->record->value('targets', ['kind' => 'unresolved', 'reason' => 'ambiguous']);
        return $this->record->value('targets', ['kind' => 'resolved', 'declaration_id' => $matches[0]]);
    }

    public function named(NativeValueReference $owner): NativeValueReference {
        $target = $this->record->value('targets', ['kind' => 'resolved', 'declaration_id' => $owner]);
        $node = $this->record->value('type_nodes', ['form' => ['kind' => 'named', 'name' => $owner['qualified_name'], 'target' => $target], 'children' => []]);
        return $this->record->value('types', ['root' => $node, 'limitations' => []]);
    }

    private function node(?Node $type, array $path, array &$limitations): NativeValueReference {
        $children = [];
        if ($type === null) {
            $form = ['kind' => 'absent'];
        } elseif ($type instanceof Name || $type instanceof Node\Identifier) {
            $name = source_text($type, $this->content);
            $form = ['kind' => 'named', 'name' => $name, 'target' => $this->binding($type)];
            if ($type instanceof Node\Identifier && strtolower($name) === 'callable') {
                $limitations[] = ['node_path' => $path, 'reason' => 'callable_signature_unavailable',
                    'location' => ['kind' => 'source', 'start_line' => $type->getStartLine(), 'end_line' => $type->getEndLine()],
                    'syntax' => ['kind' => 'observed', 'expression' => $name]];
            }
        } elseif ($type instanceof Node\NullableType) {
            $form = ['kind' => 'nullable'];
            $children[] = $this->node($type->type, [...$path, 0], $limitations);
        } elseif ($type instanceof Node\UnionType || $type instanceof Node\IntersectionType) {
            $form = ['kind' => $type instanceof Node\UnionType ? 'union' : 'intersection'];
            foreach ($type->types as $position => $child) {
                $children[] = $this->node($child, [...$path, $position], $limitations);
            }
        } else {
            $form = ['kind' => 'unsupported'];
            $limitations[] = ['node_path' => $path, 'reason' => 'unsupported_syntax',
                'location' => ['kind' => 'source', 'start_line' => $type->getStartLine(), 'end_line' => $type->getEndLine()],
                'syntax' => ['kind' => 'observed', 'expression' => source_text($type, $this->content)]];
        }
        return $this->record->value('type_nodes', ['form' => $form, 'children' => $children]);
    }
}

function type_is_optional(Node|Name|string|null $type): bool {
    if ($type instanceof Node\NullableType) {
        return true;
    }
    if ($type instanceof Node\UnionType) {
        return in_array('null', array_map(fn (Node $item): string => strtolower(type_annotation($item)), $type->types), true);
    }
    return false;
}

function attribute_argument(Arg $argument): string {
    $printer = new Standard();
    $value = $printer->prettyPrintExpr($argument->value);
    if ($argument->name !== null) {
        return node_name($argument->name) . ': ' . $value;
    }
    return $argument->unpack ? '...' . $value : $value;
}

function declaration_annotations(Stmt\ClassLike $node): array {
    $annotations = [];
    foreach ($node->attrGroups as $group) {
        foreach ($group->attrs as $attribute) {
            $arguments = array_map(attribute_argument(...), $attribute->args);
            $annotations[] = type_annotation($attribute->name)
                . ($arguments === [] ? '' : '(' . implode(', ', $arguments) . ')');
        }
    }
    return $annotations;
}

function parameter_definitions(array $params, PhpStructuralIndex $index): array {
    $minimumArguments = 0;
    foreach ($params as $position => $param) {
        if ($param->default === null && !$param->variadic) {
            $minimumArguments = $position + 1;
        }
    }
    return array_map(function (Param $param, int $position) use ($index, $minimumArguments): NativeValueReference {
        if (!$param->var instanceof Expr\Variable || !is_string($param->var->name)) {
            throw new PhpExtractorInvariantFailure('PHP parameter has no authored variable binding.');
        }
        return $index->record->value('parameters', [
            'binding' => ['kind' => 'named', 'name' => $param->var->name],
            'type' => $index->types->read($param->type),
            'kind' => $param->variadic ? 'variadic_positional' : 'positional_or_named',
            'default' => $param->default === null ? $index->record->state('parameter_defaults', 'kind', 'absent')
                : $index->record->value('parameter_defaults', ['kind' => 'authored', 'expression' => source_text($param->default, $index->content)]),
            'is_optional' => $param->variadic || ($param->default !== null && $position >= $minimumArguments),
            'is_by_reference' => $param->byRef,
        ]);
    }, $params, array_keys($params));
}

function symbol_metadata(string $name, string $visibility, Node $node, NativeSourceRecord $record): array {
    $flags = match (true) {
        $node instanceof Stmt\Class_, $node instanceof Stmt\ClassMethod,
        $node instanceof Stmt\Property, $node instanceof Stmt\ClassConst, $node instanceof Param => $node->flags,
        default => 0,
    };
    $modifiers = [];
    if (($flags & PhpParser\Modifiers::FINAL) !== 0) $modifiers[] = 'final';
    if (($flags & PhpParser\Modifiers::READONLY) !== 0) $modifiers[] = 'readonly';
    return ['visibility' => $visibility,
        'visibility_origin' => ($flags & PhpParser\Modifiers::VISIBILITY_MASK) !== 0 ? 'explicit' : 'language_default',
        'visibility_convention' => $record->namingConvention(visibility_intent($name, 'public')),
        'modifiers' => $modifiers];
}

final class PhpExtractorInvariantFailure extends RuntimeException {}

final class NativeValueReference implements JsonSerializable, ArrayAccess {
    public int $index = 0;

    public function __construct(public readonly array|string $document) {}
    public function jsonSerialize(): int { return $this->index; }
    public function offsetExists(mixed $offset): bool { return isset($this->document[$offset]); }
    public function offsetGet(mixed $offset): mixed { return $this->document[$offset]; }
    public function offsetSet(mixed $offset, mixed $value): void {
        throw new PhpExtractorInvariantFailure('Native values are immutable.');
    }
    public function offsetUnset(mixed $offset): void {
        throw new PhpExtractorInvariantFailure('Native values are immutable.');
    }
}

final class NativeValueTable {
    private array $values = [];

    public function add(array|string $document, string $key): NativeValueReference {
        return $this->values[$key] ??= new NativeValueReference($document);
    }

    public function encode(int $offset): array {
        $documents = [];
        foreach ($this->values as $value) {
            $value->index = $offset++;
            $documents[] = $value->document;
        }
        return $documents;
    }
}

final class NativeSourceRecord {
    private array $tables = [];
    private array $states = [];
    private array $coverages = [];
    private array $conventions = [];
    private ?NativeValueReference $members = null;
    public readonly NativeValueReference $sourceId;
    public readonly NativeValueReference $contentDigest;

    public function __construct(string $sourceId, string $contentDigest) {
        foreach (['texts', 'identities', 'targets', 'coverages', 'member_inventories',
                  'namespaces', 'placements', 'assignments', 'visibility_conventions', 'callable_memberships',
                  'parameter_defaults', 'parameter_metadata', 'type_nodes', 'types', 'declaration_payloads', 'property_payloads', 'parameters'] as $name) {
            $this->tables[$name] = new NativeValueTable();
        }
        $this->sourceId = $this->value('texts', $sourceId);
        $this->contentDigest = $this->value('texts', $contentDigest);
    }

    public function value(string $table, array|string $document): NativeValueReference {
        $key = match ($table) {
            'texts' => $document,
            'type_nodes' => $this->typeKey($document),
            'types' => $document['limitations'] === [] ? (string) spl_object_id($document['root'])
                : spl_object_id($document['root']) . ':' . serialize($document['limitations']),
            'identities' => serialize([$document['family'], $document['qualified_name'], $document['ordinal']]),
            'targets' => $document['kind'] === 'resolved' ? 'resolved:' . spl_object_id($document['declaration_id'])
                : 'unresolved:' . $document['reason'],
            'namespaces' => $document['kind'] === 'none' ? 'none'
                : serialize([$document['namespace_reference'], spl_object_id($document['target'])]),
            'placements' => serialize([$document['lexical_scope']['kind'],
                $document['lexical_scope']['kind'] === 'file' ? 0 : spl_object_id($document['lexical_scope']['declaration_id']),
                spl_object_id($document['namespace'])]),
            'member_inventories' => serialize([spl_object_id($document['methods']), spl_object_id($document['abstract_methods']),
                spl_object_id($document['properties']), spl_object_id($document['signatures'])]),
            'parameters' => serialize([$document['binding'], spl_object_id($document['type']), $document['kind'],
                spl_object_id($document['default']), $document['is_optional'], $document['is_by_reference']]),
            'assignments', 'parameter_defaults', 'parameter_metadata', 'visibility_conventions',
            'callable_memberships', 'coverages', 'declaration_payloads', 'property_payloads' => serialize($document),
            default => throw new PhpExtractorInvariantFailure('Unknown native value table: ' . $table),
        };
        return $this->tables[$table]->add($document, $key);
    }

    public function state(string $table, string $discriminator, string $value): NativeValueReference {
        return $this->states[$table][$discriminator][$value] ??=
            $this->value($table, [$discriminator => $value]);
    }

    private function typeKey(array $document): string {
        $kind = $document['form']['kind'];
        if ($kind === 'named') return 'named:' . spl_object_id($document['form']['target']) . ':' . $document['form']['name'];
        $key = $kind;
        foreach ($document['children'] as $child) $key .= ':' . spl_object_id($child);
        return $key;
    }

    public function coverage(array $limitations, string $status): NativeValueReference {
        if ($limitations !== []) return $this->value('coverages', ['status' => 'incomplete', 'limitations' => $limitations]);
        return $this->coverages[$status] ??= $this->value('coverages', ['status' => $status, 'limitations' => []]);
    }

    public function namingConvention(string $value): NativeValueReference {
        return $this->conventions[$value] ??= $this->value('visibility_conventions', ['kind' => 'naming', 'value' => $value]);
    }

    public function memberInventory(): NativeValueReference {
        return $this->members ??= $this->value('member_inventories', [
            'methods' => $this->coverage([], 'complete'), 'abstract_methods' => $this->coverage([], 'complete'),
            'properties' => $this->coverage([], 'complete'), 'signatures' => $this->coverage([], 'not_applicable')]);
    }

    public function encode(array $facts): array {
        $record = ['source_id' => $this->sourceId->document];
        $offset = 0;
        foreach ($this->tables as $name => $table) {
            $record[$name] = $table->encode($offset);
            $offset += count($record[$name]);
        }
        $record['facts'] = $facts;
        return $record;
    }
}

final class PhpStructuralIndex {
    public readonly NativeSourceRecord $record;
    public readonly PhpSourceTypeReader $types;
    public array $nodes = [];
    public array $identities = [];
    public array $identitiesByQualifiedName = [];
    public array $parents = [];
    public array $scopes = [];
    public array $namespaces = [];
    public array $limitations = [];

    public function isLiteral(Expr $expression): bool {
        return $expression instanceof Node\Scalar
            || ($expression instanceof Expr\ConstFetch && in_array(strtolower($expression->name->toString()), ['true', 'false', 'null'], true));
    }

    public function __construct(public readonly string $sourceId, public readonly string $contentDigest, public readonly string $content, array $nodes) {
        $this->record = new NativeSourceRecord($sourceId, $contentDigest);
        walk_nodes($nodes, function (Node $node, array $parents): void {
            $id = spl_object_id($node);
            $this->nodes[$id] = $node;
            $this->parents[$id] = $parents;
            if ($node instanceof Node\PropertyHook) {
                $this->limit('member_relations', $node, 'Property hook method binding is not represented.');
            }
            if ($node instanceof Stmt\Foreach_ || $node instanceof Stmt\Catch_ || $node instanceof Expr\AssignRef ||
                ($node instanceof Expr\Assign && !($node->var instanceof Expr\Variable && is_string($node->var->name)))) {
                $this->limit('values', $node, 'Binding target is not represented as a named source value.');
                $this->limit('callable_values', $node, 'Callable ownership of this binding is not represented.');
            }
            $family = null;
            $name = '';
            if ($node instanceof Stmt\Namespace_) {
                $family = 'namespace';
                $name = $node->name === null ? '<global>' : str_replace('\\', '.', $node->name->toString());
            } elseif ($node instanceof Stmt\ClassLike) {
                $family = $node instanceof Stmt\Interface_ ? 'interface' : ($node instanceof Stmt\Trait_ ? 'type' : (($node instanceof Stmt\Class_ && $node->isAbstract()) ? 'abstract_class' : 'class'));
                $name = $node->name === null ? '<anonymous>@' . declaration_ordinal($node) : $node->name->toString();
            } elseif ($node instanceof Stmt\ClassMethod || $node instanceof Stmt\Function_) {
                $family = $node instanceof Stmt\ClassMethod ? 'method' : 'function';
                $name = $node->name->toString();
            } elseif ($node instanceof Expr\Closure || $node instanceof Expr\ArrowFunction) {
                $parent = $parents === [] ? null : $parents[count($parents)-1];
                $bound = $parent instanceof Expr\Assign && $parent->var instanceof Expr\Variable && is_string($parent->var->name);
                $family = $bound ? 'value' : 'callable';
                $name = $bound ? $parent->var->name : '<anonymous>@' . declaration_ordinal($node);
            }
            if ($family !== null) {
                $owner = $this->nearestIdentity($parents);
                $qualified = $owner === null || $family === 'namespace' ? $name : $owner['qualified_name'] . '.' . $name;
                $this->identities[spl_object_id($node)] = $this->createIdentity($family, $qualified, $node);
                $this->scopes[spl_object_id($node)] = $this->identities[spl_object_id($node)];
                if ($node instanceof Stmt\Namespace_) {
                    $this->namespaces[] = ['kind' => 'namespace', 'declaration_id' => $this->identities[spl_object_id($node)],
                        'placement' => $this->placement($node)];
                }
            } elseif ($node instanceof Expr\Assign && $node->var instanceof Expr\Variable && is_string($node->var->name) &&
                !($node->expr instanceof Expr\Closure || $node->expr instanceof Expr\ArrowFunction)) {
                $this->identities[spl_object_id($node)] = $this->createIdentity('value', $this->qualifiedName($node->var->name, $node), $node);
            } elseif ($node instanceof Node\Const_) {
                $this->identities[spl_object_id($node)] = $this->createIdentity('value', $this->qualifiedName($node->name->toString(), $node), $node);
            }
        });
        $classes = [];
        foreach ($this->identities as $key => $identity) {
            $this->identitiesByQualifiedName[$identity['qualified_name']][] = $key;
            $node = $this->nodes[$key];
            if ($node instanceof Stmt\ClassLike && $node->namespacedName !== null) {
                $classes[strtolower($node->namespacedName->toString())][] = $identity;
            }
        }
        $this->types = new PhpSourceTypeReader($this->record, $content, $classes);
    }

    public function visit(callable $callback): void {
        foreach ($this->nodes as $id => $node) $callback($node, $this->parents[$id]);
    }

    public function createIdentity(string $family, string $name, Node $node): NativeValueReference {
        return $this->record->value('identities', ['source_id' => $this->record->sourceId, 'content_digest' => $this->record->contentDigest,
            'family' => $family, 'qualified_name' => $name, 'ordinal' => declaration_ordinal($node)]);
    }

    public function qualifiedName(string $name, Node $node): string {
        $owner = $this->nearestIdentity($this->parents[spl_object_id($node)]);
        return $owner === null ? $name : $owner['qualified_name'] . '.' . $name;
    }

    public function limit(string $family, Node $node, string $description): void {
        $this->limitations[$family][] = ['kind' => 'unsupported_syntax', 'description' => $description,
            'location' => ['kind' => 'source', 'start_line' => $node->getStartLine(), 'end_line' => $node->getEndLine()]];
    }

    public function nearestIdentity(array $parents): ?NativeValueReference {
        for ($position = count($parents) - 1; $position >= 0; $position--) {
            $parent = $parents[$position];
            if (isset($this->scopes[spl_object_id($parent)])) return $this->scopes[spl_object_id($parent)];
        }
        return null;
    }

    public function placement(Node $node): NativeValueReference {
        $parents = $this->parents[spl_object_id($node)];
        $parent = $this->nearestIdentity($parents);
        $scope = $parent === null ? ['kind' => 'file'] : ['kind' => 'declaration', 'declaration_id' => $parent];
        $namespace = ['kind' => 'none'];
        for ($position = count($parents) - 1; $position >= 0; $position--) {
            $ancestor = $parents[$position];
            if ($ancestor instanceof Stmt\Namespace_) {
                $identity = $this->identities[spl_object_id($ancestor)];
                $namespace = ['kind' => 'member', 'namespace_reference' => $identity['qualified_name'],
                    'target' => $this->record->value('targets', ['kind' => 'resolved', 'declaration_id' => $identity])];
                break;
            }
        }
        return $this->record->value('placements', ['lexical_scope' => $scope,
            'namespace' => $this->record->value('namespaces', $namespace)]);
    }

    public function resolve(string $reference, Node $source): NativeValueReference {
        $name = str_replace('\\', '.', ltrim($reference, '\\'));
        $scope = $this->nearestIdentity($this->parents[spl_object_id($source)]);
        $prefix = $scope === null ? '' : $scope['qualified_name'];
        while (true) {
            $qualified = $prefix === '' || str_starts_with($reference, '\\') ? $name : $prefix . '.' . $name;
            $matches = $this->identitiesByQualifiedName[$qualified] ?? [];
            if (count($matches) === 1) return $this->record->value('targets', ['kind' => 'resolved', 'declaration_id' => $this->identities[$matches[0]]]);
            if (count($matches) > 1) return $this->record->value('targets', ['kind' => 'unresolved', 'reason' => 'ambiguous']);
            if ($prefix === '') return $this->record->value('targets', ['kind' => 'unresolved', 'reason' => 'external']);
            $separator = strrpos($prefix, '.');
            $prefix = $separator === false ? '' : substr($prefix, 0, $separator);
        }
    }
}

function inventory_coverage(NativeSourceRecord $record, array $limitations = [], string $status = 'complete'): NativeValueReference {
    return $record->coverage($limitations, $status);
}

function member_inventory(NativeSourceRecord $record): NativeValueReference {
    return $record->memberInventory();
}

function source_export_entry(string $name, string $kind, NativeValueReference $identity): array {
    return [
        'name' => $name,
        'local_name' => $name,
        'kind' => $kind,
        'crossing_type' => 'symbol',
        'path' => '',
        'is_relative' => false,
        'normalized_path' => '',
        'is_reexport' => false,
        'is_default' => false,
        'is_aliased' => false,
        'statement_id' => 0,
        'binding' => ['kind' => 'resolved', 'declaration_ids' => [$identity]],
    ];
}

function source_callable_entry(
    PhpStructuralIndex $index,
    string $name,
    ?NativeValueReference $ownerDeclarationId,
    string $kind,
    string $visibility,
    Node $node,
    array $parameters,
    ?Node $returnType = null,
    string $declarationKind = 'assignment',
    string $scope = 'module'
): array {
    $entry = [
        'declaration_id' => $index->identities[spl_object_id($node)],
        'source_id' => $index->record->sourceId,
        'placement' => $index->placement($node),
        'name' => $name,
        'qualified_name' => $index->identities[spl_object_id($node)]['qualified_name'],
        'kind' => $kind,
        ...symbol_metadata($name, $visibility, $node, $index->record),
        'declaration_annotations' => [],
        'line_start' => $node->getStartLine(),
        'line_end' => $node->getEndLine(),
        'line_count' => line_span($node),
        'parameters' => $parameters,
        'return_type' => $index->types->read($returnType),
        'type_parameters' => [],
        'role' => $node instanceof Stmt\ClassMethod && $node->stmts === null ? 'declaration' : 'body',
        'overload' => $index->record->state('callable_memberships', 'membership_kind', 'standalone'),
        'decorators' => [],
        'docstring' => '',
    ];
    if ($ownerDeclarationId !== null) {
        $entry['owner_declaration_id'] = $ownerDeclarationId;
    }
    if ($kind === 'callable_value') {
        $entry['declaration_kind'] = $declarationKind;
        $entry['value_kind'] = 'value_callable';
        $entry['scope'] = $scope;
    }
    return $entry;
}

function source_value_entry(
    PhpStructuralIndex $index,
    string $name,
    string $visibility,
    Node $node,
    string $declarationKind,
    string $valueKind,
    string $scope
): array {
    $metadataNode = $node;
    if ($node instanceof Node\Const_) {
        $parents = $index->parents[spl_object_id($node)];
        $metadataNode = $parents[count($parents) - 1];
    }
    return [
        'declaration_id' => $index->identities[spl_object_id($node)],
        'placement' => $index->placement($node),
        'name' => $name,
        ...symbol_metadata($name, $visibility, $metadataNode, $index->record),
        'line_count' => line_span($node),
        'declaration_kind' => $declarationKind,
        'value_kind' => $valueKind,
        'scope' => $scope,
    ];
}

function source_property_entry(
    PhpStructuralIndex $index,
    NativeValueReference $ownerDeclarationId,
    string $name,
    Node $node,
    NativeValueReference $type,
    NativeValueReference $payload,
    bool $isOptional,
    string $visibility,
    string $memberKind,
    Node $declaration,
    string $origin,
    ?Expr $default
): array {
    if ($default === null) {
        $assignment = ['kind' => 'unassigned', 'expression' => '', 'reference' => ''];
    } else {
        $literal = $index->isLiteral($default);
        $reference = !$literal && $default instanceof Expr\ConstFetch;
        $assignment = ['kind' => $literal ? 'literal' : ($reference ? 'reference' : 'unresolved'),
            'expression' => source_text($default, $index->content),
            'reference' => $reference ? $default->name->toString() : ''];
    }
    return [
        'declaration_id' => $index->createIdentity('property', $ownerDeclarationId['qualified_name'] . '.' . $name, $node),
        'owner_declaration_id' => $ownerDeclarationId,
        'placement' => $index->placement($node),
        'name' => $name,
        'is_optional' => $isOptional,
        'type' => $type,
        'payload' => $payload,
        ...symbol_metadata($name, $visibility, $declaration, $index->record),
        'member_kind' => $memberKind,
        'origins' => [['kind' => $origin, 'placement' => $index->placement($node),
            'line_start' => $node->getStartLine(), 'line_end' => $node->getEndLine()]],
        'assigned_values' => [$index->record->value('assignments', $assignment)],
    ];
}

function value_kind(?Expr $expr, PhpStructuralIndex $index): string {
    if ($expr === null) {
        return 'value_unknown';
    }
    if ($expr instanceof Expr\Closure || $expr instanceof Expr\ArrowFunction) {
        return 'value_callable';
    }
    if ($expr instanceof Expr\New_ || $expr instanceof Expr\Array_) {
        return 'value_object';
    }
    if ($index->isLiteral($expr)) {
        return 'value_literal';
    }
    return 'value_unknown';
}

function expr_name(Node|Name|string|null $expr): string {
    if ($expr instanceof Name || $expr instanceof Node\Identifier) {
        return node_name($expr);
    }
    if ($expr instanceof Stmt\Class_) {
        return $expr->name !== null ? node_name($expr->name) : '';
    }
    if ($expr instanceof Expr\Variable) {
        return '$' . var_name($expr);
    }
    if ($expr instanceof Expr\PropertyFetch) {
        return expr_name($expr->var) . '->' . node_name($expr->name);
    }
    if ($expr instanceof Expr\StaticPropertyFetch) {
        return expr_name($expr->class) . '::$' . node_name($expr->name);
    }
    if ($expr instanceof Expr\MethodCall) {
        return expr_name($expr->var) . '->' . node_name($expr->name);
    }
    if ($expr instanceof Expr\StaticCall) {
        return expr_name($expr->class) . '::' . node_name($expr->name);
    }
    if ($expr instanceof Expr\FuncCall) {
        return expr_name($expr->name);
    }
    if ($expr instanceof Expr\New_) {
        return expr_name($expr->class);
    }
    return '';
}

function expression_target_name(string $expression): string {
    if (str_contains($expression, '->')) {
        $parts = explode('->', $expression);
        return end($parts) ?: $expression;
    }
    if (str_contains($expression, '::')) {
        $parts = explode('::', $expression);
        return ltrim(end($parts) ?: $expression, '$');
    }
    return trim($expression, '$\\');
}

function source_text(Node $node, string $content): string {
    if ($node->getStartFilePos() < 0 || $node->getEndFilePos() < $node->getStartFilePos()) {
        throw new PhpExtractorInvariantFailure('PHP syntax has no authored source range.');
    }
    return substr($content, $node->getStartFilePos(), $node->getEndFilePos() - $node->getStartFilePos() + 1);
}

function collect_imports(string $content, PhpStructuralIndex $index): array {
    $imports = [];
    $statementId = 0;

    $index->visit(function (Node $node, array $parents) use ($content, $index, &$imports, &$statementId): void {
        if (!$node instanceof Stmt\Use_ && !$node instanceof Stmt\GroupUse) {
            return;
        }
        $scope = $index->nearestIdentity($index->parents[spl_object_id($node)]);
        if ($scope !== null && $scope['family'] !== 'namespace') {
            return;
        }

        $statementId++;
        $prefix = $node instanceof Stmt\GroupUse ? source_text($node->prefix, $content) . '\\' : '';
        foreach ($node->uses as $use) {
            $path = $prefix . source_text($use->name, $content);
            $alias = $use->alias !== null ? node_name($use->alias) : '';
            $symbolName = imported_symbol_name($path);
            $imports[] = [
                'path' => $path,
                'is_relative' => false,
                'normalized_path' => normalize_import_path($path),
                'imported_name' => '',
                'is_aliased' => $alias !== '',
                'crossing_type' => 'symbol',
                'file_barrier_crossed' => true,
                'statement_id' => $statementId,
                'join_key' => import_parent_path($path),
                'uses_joined_import' => count($node->uses) > 1,
                'imported_symbols' => [[
                    'name' => $symbolName,
                    'alias' => $alias,
                    'is_aliased' => $alias !== '',
                    'is_default' => false,
                    'is_namespace' => false,
                    'is_star' => false,
                ]],
            ];
        }
    });

    return $imports;
}

function collect_definitions(PhpStructuralIndex $index, array $callables): array {
    $declarations = [];
    $exports = [];
    $relations = [];
    $index->visit(function (Node $node, array $parents) use ($index, $callables, &$declarations, &$exports, &$relations): void {
        if ($node instanceof Stmt\Function_) {
            $identity = $index->identities[spl_object_id($node)];
            $exports[] = source_export_entry($identity['qualified_name'], 'function', $identity);
            return;
        }
        if (!$node instanceof Stmt\ClassLike) return;
        $identity = $index->identities[spl_object_id($node)];
        $kind = $node instanceof Stmt\Trait_ ? 'trait' : ($node instanceof Stmt\Enum_ ? 'enum' : $identity['family']);
        $properties = [];
        foreach ($node->stmts as $member) {
            if ($member instanceof Stmt\Property) {
                foreach ($member->props as $property) {
                    $properties[] = source_property_entry($index, $identity, $property->name->toString(), $property,
                        $index->types->read($member->type), $index->record->state('property_payloads', 'kind', 'ordinary'), type_is_optional($member->type), member_visibility($member), $member->isStatic() ? 'static' : 'instance', $member, 'field', $property->default);
                }
            } elseif ($member instanceof Stmt\ClassMethod) {
                foreach ($member->params as $parameter) {
                    if ($parameter->flags !== 0 && $parameter->var instanceof Expr\Variable && is_string($parameter->var->name)) {
                        $properties[] = source_property_entry($index, $identity, $parameter->var->name, $parameter,
                            $index->types->read($parameter->type), $index->record->state('property_payloads', 'kind', 'ordinary'), type_is_optional($parameter->type), parameter_visibility($parameter), 'instance', $parameter, 'promoted_parameter', $parameter->default);
                    }
                }
            } elseif ($member instanceof Stmt\EnumCase && $node instanceof Stmt\Enum_) {
                $properties[] = source_property_entry($index, $identity, $member->name->toString(), $member,
                    $index->types->named($identity),
                    $index->record->value('property_payloads', ['kind' => 'enum_member', 'backing_type' => $index->types->read($node->scalarType)]),
                    false, 'public', 'static', $member, 'enum_member', $member->expr);
            } elseif ($member instanceof Stmt\TraitUse) {
                foreach ($member->traits as $trait) $relations[] = $index->types->relation($identity, 'uses_trait', $trait);
            }
        }
        $methods = [];
        $abstract = [];
        foreach ($node->getMethods() as $method) {
            $methodId = $index->identities[spl_object_id($method)];
            foreach ($callables as $callable) {
                if ($callable['declaration_id'] === $methodId) {
                    if ($method->isAbstract() || $node instanceof Stmt\Interface_) $abstract[] = $callable;
                    else $methods[] = $callable;
                }
            }
        }
        $targets = [];
        if ($node instanceof Stmt\Class_) {
            if ($node->extends !== null) $targets[] = ['extends', $node->extends];
            foreach ($node->implements as $target) $targets[] = ['implements', $target];
        } elseif ($node instanceof Stmt\Interface_) {
            foreach ($node->extends as $target) $targets[] = ['extends', $target];
        } elseif ($node instanceof Stmt\Enum_) {
            foreach ($node->implements as $target) $targets[] = ['implements', $target];
        }
        foreach ($targets as [$relationKind, $target]) $relations[] = $index->types->relation($identity, $relationKind, $target);
        $declarations[] = ['declaration_id' => $identity, 'kind' => $kind, 'name' => $identity['qualified_name'],
            ...symbol_metadata($identity['qualified_name'], 'public', $node, $index->record), 'declaration_annotations' => declaration_annotations($node),
            'type_parameters' => [], 'payload' => $index->record->state('declaration_payloads', 'kind', 'ordinary'),
            'line_count' => line_span($node), 'methods' => $methods, 'abstract_methods' => $abstract, 'properties' => $properties,
            'signatures' => [], 'inventory' => member_inventory($index->record), 'placement' => $index->placement($node)];
        if ($node->name !== null) $exports[] = source_export_entry($identity['qualified_name'],
            in_array($kind, ['trait', 'enum'], true) ? 'type' : $kind, $identity);
    });
    return ['declarations' => $declarations, 'exports' => $exports, 'declaration_relations' => $relations];
}

function collect_values_and_callables(PhpStructuralIndex $index): array {
    $values = [];
    $callables = [];
    $callableRanges = [];

    $addCallable = function (array $entry, Node $node) use (&$callables, &$callableRanges): void {
        $callables[] = $entry;
        $callableRanges[spl_object_id($node)] = $entry['declaration_id'];
    };

    $index->visit(function (Node $node, array $parents) use (
        $index,
        &$values,
        $addCallable
    ): void {
        if ($node instanceof Expr\Assign && $node->var instanceof Expr\Variable && is_string($node->var->name)) {
            if (!$node->expr instanceof Expr\Closure && !$node->expr instanceof Expr\ArrowFunction) {
                $values[] = source_value_entry(
                    $index,
                    $node->var->name,
                    'private',
                    $node,
                    'assignment',
                    value_kind($node->expr, $index),
                    function_parent($parents) === null ? 'module' : 'local'
                );
            }
        }

        if ($node instanceof Stmt\Const_) {
            foreach ($node->consts as $const) {
                $values[] = source_value_entry(
                    $index,
                    $const->name->toString(),
                    'public',
                    $const,
                    'constant',
                    value_kind($const->value, $index),
                    'module'
                );
            }
        }

        if ($node instanceof Stmt\ClassConst) {
            foreach ($node->consts as $const) {
                $values[] = source_value_entry(
                    $index,
                    $const->name->toString(),
                    member_visibility($node),
                    $const,
                    'constant',
                    value_kind($const->value, $index),
                    'member'
                );
            }
        }

        if ($node instanceof Stmt\Function_) {
            $name = node_name($node->name);
            $addCallable(source_callable_entry(
                $index,
                $name,
                null,
                'function',
                'public',
                $node,
                parameter_definitions($node->params, $index),
                $node->returnType
            ), $node);
            return;
        }

        if ($node instanceof Stmt\ClassMethod) {
            $owner = nearest_parent($parents, Stmt\ClassLike::class);
            if (!$owner instanceof Stmt\ClassLike) throw new PhpExtractorInvariantFailure('PHP method has no native class owner.');
            $ownerDeclarationId = $index->identities[spl_object_id($owner)];
            $name = node_name($node->name);
            $kind = $name === '__construct' ? 'constructor' : ($node->isStatic() ? 'static_method' : 'instance_method');
            $addCallable(source_callable_entry(
                $index,
                $name,
                $ownerDeclarationId,
                $kind,
                member_visibility($node),
                $node,
                parameter_definitions($node->params, $index),
                $node->returnType
            ), $node);
            return;
        }

        if ($node instanceof Expr\Closure || $node instanceof Expr\ArrowFunction) {
            $parent = $parents[count($parents) - 1];
            $bound = $parent instanceof Expr\Assign && $parent->var instanceof Expr\Variable && is_string($parent->var->name);
            $name = $bound ? $parent->var->name : '<anonymous>@' . declaration_ordinal($node);
            $addCallable(source_callable_entry(
                $index,
                $name,
                null,
                $bound ? 'callable_value' : 'anonymous',
                'private',
                $node,
                parameter_definitions($node->params, $index),
                $node->returnType,
                'assignment',
                function_parent($parents) === null ? 'module' : 'local'
            ), $node);
        }
    });

    return [
        'values' => $values,
        'callables' => $callables,
        'callable_ranges' => $callableRanges,
    ];
}

function collect_calls(PhpStructuralIndex $index, array $callables, array $callableRanges): array {
    $calls = [];
    $targets = [];
    $constructors = [];
    foreach ($callables as $callable) {
        $targets[spl_object_id($callable['declaration_id'])][] = $callable['declaration_id'];
        if ($callable['kind'] === 'constructor') {
            $constructors[spl_object_id($callable['owner_declaration_id'])][] = $callable['declaration_id'];
        }
    }
    $nextOrdinalByOwner = array_fill_keys(array_keys($callableRanges), 1);
    $index->visit(function (Node $node, array $parents) use (&$calls, &$nextOrdinalByOwner, $index, $callableRanges, $targets, $constructors): void {
        if (!$node instanceof Expr\FuncCall && !$node instanceof Expr\MethodCall && !$node instanceof Expr\NullsafeMethodCall && !$node instanceof Expr\StaticCall && !$node instanceof Expr\New_) return;
        $owner = function_parent($parents);
        if ($owner === null) return;
        $range = $callableRanges[spl_object_id($owner)];
        $expression = $node instanceof Expr\FuncCall ? expr_name($node->name) : ($node instanceof Expr\New_ ? expr_name($node->class) : expr_name($node));
        $reference = $expression;
        $dynamic = false;
        if ($node instanceof Expr\MethodCall || $node instanceof Expr\NullsafeMethodCall) {
            $class = nearest_parent($parents, Stmt\ClassLike::class);
            if ($class !== null && $node->var instanceof Expr\Variable && $node->var->name === 'this' && $node->name instanceof Node\Identifier) {
                $reference = '\\' . $index->identities[spl_object_id($class)]['qualified_name'] . '.' . $node->name->toString();
            } else $dynamic = true;
        } elseif ($node instanceof Expr\StaticCall) {
            if ($node->class instanceof Name && $node->name instanceof Node\Identifier) {
                $class = nearest_parent($parents, Stmt\ClassLike::class);
                $reference = $node->class->toString();
                if ($reference === 'self' && $class !== null) $reference = '\\' . $index->identities[spl_object_id($class)]['qualified_name'];
                elseif (in_array($reference, ['static', 'parent'], true)) $dynamic = true;
                $reference .= '.' . $node->name->toString();
            } else $dynamic = true;
        } elseif ($node instanceof Expr\FuncCall && $node->name instanceof Expr\Variable && is_string($node->name->name)) {
            $reference = $node->name->name;
        } elseif ($node instanceof Expr\FuncCall && !$node->name instanceof Name) $dynamic = true;
        elseif ($node instanceof Expr\New_ && !$node->class instanceof Name) $dynamic = true;
        $target = $dynamic ? ['kind' => 'unresolved', 'reason' => 'dynamic'] : $index->resolve($reference, $node);
        $candidates = [];
        if ($target['kind'] === 'resolved') {
            $targetId = spl_object_id($target['declaration_id']);
            $candidates = $node instanceof Expr\New_ ? ($constructors[$targetId] ?? []) : ($targets[$targetId] ?? []);
        }
        $calls[] = ['source_callable_id' => $range, 'ordinal' => $nextOrdinalByOwner[spl_object_id($owner)]++,
            'target_callable_id' => count($candidates) === 1 ? $candidates[0] : null, 'source_id' => $index->record->sourceId,
            'line' => $node->getStartLine(), 'expression' => $expression === '' ? (new Standard())->prettyPrintExpr($node) : $expression,
            'resolution' => count($candidates) === 1 ? 'resolved' : ($dynamic ? 'dynamic' : 'unresolved'), 'target_name' => expression_target_name($expression)];
    });
    return $calls;
}

function extract_file(Parser $parser, string $path, ?string $sourceId = null, ?string $sourcesRoot = null): array {
    $content = file_get_contents($path);
    if ($content === false) {
        fwrite(STDERR, "Unable to read PHP file: {$path}\n");
        exit(1);
    }

    try {
        $nodes = $parser->parse($content) ?? [];
        $resolver = new \PhpParser\NodeVisitor\NameResolver(null, ['replaceNodes' => false]);
        $nodes = (new \PhpParser\NodeTraverser($resolver))->traverse($nodes);
    } catch (Error $error) {
        if ($error->getStartLine() < 1 || !$error->hasColumnInfo()) {
            throw new PhpExtractorInvariantFailure("PHP parser omitted the source parse location for {$path}.", previous: $error);
        }
        $failure = [
            'code' => 'source_parse',
            'language' => 'php',
            'path' => $path,
            'line' => $error->getStartLine(),
            'column' => $error->getStartColumn($content),
            'diagnostic' => $error->getRawMessage(),
        ];
        fwrite(STDERR, 'modwire-error:' . json_encode($failure, JSON_THROW_ON_ERROR) . "\n");
        exit(1);
    }

    $root = $sourcesRoot ?? dirname($path);
    $resolvedSourceId = $sourceId ?? source_id_for_path($path, $root);
    $index = new PhpStructuralIndex($resolvedSourceId, hash('sha256', $content), $content, $nodes);
    $graph = collect_values_and_callables($index);
    $definitions = collect_definitions($index, $graph['callables']);
    foreach ($graph['values'] as $value) {
        if ($value['declaration_kind'] === 'constant' && $value['scope'] === 'module') {
            $definitions['exports'][] = source_export_entry($value['name'], 'value', $value['declaration_id']);
        }
    }
    $inventory = [];
    foreach (['declarations', 'functions', 'values', 'callable_values', 'anonymous_callables', 'namespaces', 'exports'] as $family) $inventory[$family] = inventory_coverage($index->record, $index->limitations[$family] ?? []);
    $inventory['unresolved_methods'] = inventory_coverage($index->record, [], 'not_applicable');
    $inventory['callable_aliases'] = inventory_coverage($index->record, [], 'not_applicable');
    $inventory['member_relations'] = inventory_coverage($index->record, $index->limitations['member_relations'] ?? []);

    return $index->record->encode([
        'imports' => collect_imports($content, $index),
        'exports' => $definitions['exports'],
        'namespaces' => $index->namespaces,
        'inventory' => $inventory,
        'unresolved_methods' => [],
        'callable_aliases' => [],
        'member_relations' => [],
        'declarations' => $definitions['declarations'],
        'functions' => array_values(array_filter(
            $graph['callables'],
            fn (array $callable): bool => $callable['kind'] === 'function'
        )),
        'values' => $graph['values'],
        'callable_values' => array_values(array_filter(
            $graph['callables'],
            fn (array $callable): bool => $callable['kind'] === 'callable_value'
        )),
        'anonymous_callables' => array_values(array_filter(
            $graph['callables'],
            fn (array $callable): bool => $callable['kind'] === 'anonymous'
        )),
        'calls' => collect_calls($index, $graph['callables'], $graph['callable_ranges']),
        'declaration_relations' => $definitions['declaration_relations'],
        'line_count' => line_count_for_content($content),
        'code_line_count' => code_line_count_for_content($content),
        'public_symbol_count' => count($definitions['exports']),
    ]);
}

function write_batch_from_stdin(string $sourcesRoot): void {
    $parser = (new ParserFactory())->createForHostVersion();
    $pathsBySourceId = json_decode(stream_get_contents(STDIN), true);
    if (!is_array($pathsBySourceId)) {
        fwrite(STDERR, "Expected a JSON object mapping source ids to PHP file paths.\n");
        exit(1);
    }

    foreach ($pathsBySourceId as $sourceId => $path) {
        if (!is_string($sourceId) || !is_string($path)) {
            fwrite(STDERR, "Expected source ids and paths to be strings.\n");
            exit(1);
        }
        echo json_encode(extract_file($parser, $path, $sourceId, $sourcesRoot), JSON_THROW_ON_ERROR) . "\n";
        fflush(STDOUT);
    }
}

if (($argv[1] ?? null) === '--batch') {
    write_batch_from_stdin($argv[2] ?? getcwd());
} else {
    echo json_encode(extract_file((new ParserFactory())->createForHostVersion(), $argv[1], null, $argv[2] ?? dirname($argv[1])));
}
