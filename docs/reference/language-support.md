# Language support and limits

Modwire applies one architecture vocabulary to one language source set per report.
The common model does not mean that every parser emits every fact with identical
completeness. This page states the runtime contract and the capability differences.

## Runtime and source support

| Language | Registered extractor descriptor | Source extensions | Required runtime | Repository CI coverage |
| --- | --- | --- | --- | --- |
| Python | [modwire.python.ast](../../src/modwire/extraction/extractors/python/extractor.py) | `.py` | Python 3.12 or newer | [Workflow Python matrix](../../.github/workflows/ci.yml) and [extractor runtime pin](../../language-capabilities/contracts/python.yaml) |
| TypeScript | [modwire.typescript.ts-morph](../../src/modwire/extraction/extractors/typescript/extractor.py) | `.ts`, `.tsx`, `.js`, `.jsx` | Node.js 20 or 22 and newer | [Matrix runtime pin](../../language-capabilities/contracts/typescript.yaml) |
| PHP | [modwire.php.php-parser](../../src/modwire/extraction/extractors/php/extractor.py) | `.php` | PHP 8.1 or newer | [Matrix runtime pin](../../language-capabilities/contracts/php.yaml) |
| Java | [modwire.java.javaparser](../../src/modwire/extraction/extractors/java/extractor.py) | `.java` | Java 17 or newer | [Matrix runtime pin](../../language-capabilities/contracts/java.yaml) |
| Ruby | [modwire.ruby.prism](../../src/modwire/extraction/extractors/ruby/extractor.py) | `.rb` | Ruby 4.0.x with Prism 1.9.x | [Matrix runtime and Prism pins](../../language-capabilities/contracts/ruby.yaml) |

The linked descriptors own each extractor's identity and structural version.
Both values accompany every public CodeMap in `producer.extractor`.

Both CI jobs obtain exact external runtime and package versions from the root
capability index through the runtime-contract export. The package job selects
Python versions from its workflow matrix; the extractor job uses the Python pin.

The Python requirement comes from the Modwire package. The Node.js range comes from
the bundled TypeScript extractor's package metadata. The PHP extractor uses PHP 8.1
syntax; its bundled `nikic/php-parser` library has a lower PHP 7.4 floor, which does
not lower the executable extractor requirement. Node.js and PHP must be available
on `PATH`. The Java extractor uses JavaParser Core in Java 25 syntax mode without
JavaSymbolSolver and runs as a bundled executable JAR. Java must also be available
on `PATH`. The Ruby extractor runs a bundled script against Prism without loading the
analysed application. Ruby and Prism must satisfy their declared version ranges.
Modwire reports an unavailable or incompatible runtime as a public failure.

## Fact-capability coverage

`Supported` means the extractor declares complete support for the fact family it
publishes. `Partial` means the extractor deliberately publishes only the stated
subset. `Unsupported` means consumers must not infer that fact from an empty result.

Read `code_map.producer.capabilities` for the status and limits of each fact
family. The [`language-capabilities.yaml`](../../language-capabilities.yaml)
index links each language to its contract. The
[scenario catalog](../../language-capabilities/scenarios/catalog.yaml) pairs
source examples with the public facts each extractor should report.

## Explicit no-result declarations

Use `method.return_type.root.form.kind is SourceTypeKind.NO_RESULT` to check
for an explicit no-result declaration. Read
`code_map.producer.extractor.type_forms[SourceTypeKind.NO_RESULT]` to check
extractor support, including on an empty scan.

| Language | Supported declaration | Other return types |
| --- | --- | --- |
| Python | `-> None`, including quoted annotations and `Callable` results | `NoneType` is a name. |
| TypeScript | `void` in callable, call signature and function type results | `Promise<void>` has a type argument. |
| Java | Primitive `void` on a method | `Void` and `java.lang.Void` are named types. |
| PHP | Built-in `void`, case-insensitive | `never` is a separate type. |
| Ruby | Unsupported | Untyped methods have an `ABSENT` result, even if the body returns `nil`. |

A missing annotation has kind `ABSENT`. A named value type keeps its name and
binding, including an unresolved binding. A `NO_RESULT` leaf contributes
`no_result` to `type_tokens` and no name to `type_reference_names`.
In `Callable[[None], None]` only the final child is a no-result declaration.
Limitations on other children keep their own paths.

**Saved data.** Code Map schema 22 and implementation manifest schema 14
require the producer's `no_result` capability. Regenerate older maps from source
and rebuild their manifests. A stored name alone cannot establish its role.

## Enum members in type arguments

Python `Literal[State.READY, State.DONE]` and TypeScript `State.READY | State.DONE`
preserve the two alternatives in source order. When the reader resolves a member to
an enum declaration in the same file, its leaf has kind `SourceTypeKind.ENUM_MEMBER`.
The leaf's `form.owner_declaration_id` identifies the enum and `form.member_declaration_id`
identifies the member. For an unknown member of that enum, the limitation's `node_path`
identifies the affected argument. The resolved alternatives keep their identities.

## Relationship-capability coverage

Relationship coverage separates semantic understanding from inventory completeness.
`Supported` inventory means an empty result is trustworthy inside the stated static
family boundary. Semantic support can remain partial when Modwire preserves every
authored fact but cannot resolve its complete runtime meaning.

Read `code_map.producer.relationship_capabilities` for the semantic and
inventory status of each relationship family.

The inventory boundary contains authored declaration relations, static member and
callable references, assigned values when supported, and authored source
dependencies. It does not contain runtime calls, reflection, dynamic loading,
dependency-injection wiring, generated behavior, or framework conventions. An empty
relationship family is not evidence of absence unless its inventory status is
`Supported`.

## Computed properties and member completeness

Computed properties record their declaration owner, type and accessor origin.
A method name alone does not establish a property. A TypeScript getter declared
with `void` has a no-result return slot. Its property keeps the ordinary type `void`.

| Language | Supported property evidence | Boundary |
| --- | --- | --- |
| Python | Built-in `property`, its bound getter/setter decorators, and `functools.cached_property`, including proven import aliases and module-qualified bindings | Unknown or shadowed decorators, decorator calls, and unsupported stacks retain methods with localized incomplete property coverage. |
| TypeScript | Native getter/setter declarations, combined into a property with accessor origins | Ordinary methods remain methods. |
| Java | Annotation members represented as accessor properties | Conventional getter names do not establish properties. |
| PHP | Native declared properties, including the field evidence of hooked properties | Property-hook method binding retains its explicit unsupported limitation. |
| Ruby | `attr_reader`, `attr_writer`, and `attr_accessor` declarations | Missing type annotations remain absent; arbitrary framework DSL calls do not establish properties. |

Python accepts a built-in property/getter/setter decorator alone or outside an
`abc.abstractmethod` decorator. A cached property requires a single recognized
`functools.cached_property` decorator. Cached properties do not acquire built-in
property getter/setter semantics. Unknown wrappers around a recognized decorator
leave the member unresolved. Known ordinary method decorators, including
`staticmethod`, `classmethod`, `abstractmethod`, `typing.final`, `typing.overload`
and their supported `typing_extensions` equivalents, remain ordinary methods.

An unresolved Python property candidate retains its authored method or directly
nested declaration and a `SourcePropertyCandidateRelation`. The relation records
the source identity, owner identity, source location, and unresolved reason; it has
no property target. Only its owning declaration's property inventory becomes
incomplete; reliable sibling properties remain available. Functions decorated with
`enum.member` and nested declarations in proven enum owners retain this uncertainty
instead of claiming complete absence. Nested declarations with proven `enum.nonmember`
or enum name exclusions do not become candidates. Full function-backed and
class-backed enum-member extraction remains unsupported.
Public validation requires localized incomplete property coverage for unresolved
candidate, getter, and setter relations. Removing that limitation while retaining
the unresolved evidence cannot produce a valid complete inventory.

An inventory of member relations can be complete even when a recorded target is
unresolved. Inventory completeness and target resolution describe different facts.
Runtime-generated properties and inherited-member flattening remain outside this
static boundary.

## Deliberate boundaries

- A report selects exactly one language. Modwire does not construct cross-language
  dependency edges in one report.
- Modwire checks declared rules against statically extracted facts. It does not
  infer the intended architecture or observe runtime calls.
- Glob tags are explicit project configuration, not framework conventions guessed
  from directory names.
- An implementation manifest records observed facts and provenance. It does not
  certify compliance with an architecture.
- The caller owns installation and lifecycle of required external runtimes.
