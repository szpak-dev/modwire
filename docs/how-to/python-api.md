# Use Modwire through the Python API

Use `modwire.application` when another tool needs extraction, queries, architecture
reports, cache diagnostics, or an implementation manifest without parsing CLI
output.

## Extract and analyse source

Create the public application and validate configuration before analysis. This
example runs against the same Python source used by the tutorial:

```{literalinclude} ../_examples/python_api.py
:language: python
```

`generate_queryable_map` performs filesystem work through Modwire's CLI boundary
and returns a `QueryableCodeMap`. The example queries files and tracked dependencies,
selects a report by its public metadata, and asserts the observable violation count
without reaching into extractor internals. The repository test suite executes this
file, so its configuration, public imports, and expected result cannot drift as
unchecked prose.

## Read collection and enum evidence

Inspect a tuple node's `SourceTupleTypeForm.element_mode`. `FIXED` means its
children are ordered positions; `REPEATED` means its single child is the type of
zero or more elements. Nested tuples retain their own modes. Unsupported child
types keep their paths and limitations on the containing `SourceTypeObservation`.

An enum member has `SourceEnumMemberPropertyPayload`, an `ENUM_MEMBER` origin,
and a typed `owner_declaration_id` identifying its nominal enum declaration.
Its `type` names that enum. Read `payload.backing_type` for the separately observed
backing type and `assigned_values` for authored value evidence. An absent backing
type means none applies; an unsupported backing type carries a limitation. Ordinary
strings, integers, and constants do not acquire enum membership from their values.
Python enum members remain non-optional even when their backing value is `None`
or their authored backing annotation is nullable.

These are `CodeMap` contracts. The implementation manifest remains its documented
projection of source facts, rather than a replacement for the complete type trees.

## Reuse cached extraction and reports

Supply explicit cache ownership:

```python
from modwire.application import CacheOptions

cache = CacheOptions(
    directory=".modwire/cache",
    namespace="documentation-example",
    max_bytes=512 * 1024 * 1024,
)
cached_map = application.generate_queryable_map_cached_with_diagnostics(
    "python",
    ".",
    policy,
    cache,
)
cached_reports = application.analyze_cached_with_diagnostics(
    cached_map.value,
    config,
    cache,
)
```

Each `CachedResult` contains the value and one `CacheOutcome` per applicable stage.
The outcomes expose counts and reuse state, never cache keys or source contents.

## Publish an implementation manifest

An implementation manifest records observed source facts and provenance. It does not
claim that the implementation satisfies an intended architecture.

```python
from modwire.application import ModwireApplication, ScanPolicy

application = ModwireApplication.create()
policy = ScanPolicy(excluded_patterns=(".git/**", ".modwire/**"))
code_map = application.generate_map("python", ".", policy)
manifest_format = application.implementation_manifest_formats()[0]
document = application.implementation_manifest(code_map, manifest_format)
manifest = application.read_implementation_manifest(document)

assert manifest_format.id == "canonical-json"
assert document.verify_digest()

with open("implementation-manifest.json", "w", encoding="utf-8") as target:
    target.write(document.payload)
```

`read_implementation_manifest` validates the published schema, canonical content, and declared digest
before returning the typed manifest. Inspect
`manifest.producer.relationship_capabilities` before treating an empty relationship
family as evidence of absence.
