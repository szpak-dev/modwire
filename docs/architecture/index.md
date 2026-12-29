# Architecture

Modwire separates language-specific source extraction from language-neutral
architecture analysis. Applications use `ModwireApplication`; the command-line layer
coordinates filesystem access, extractor processes, configuration, reporting, and the
persistent cache.

The [Modwire architecture convention](convention.md) describes the architecture
Modwire favours in a user's system. This page describes Modwire itself.

## Package layout

```text
modwire/
├── application.py    ModwireApplication, the public composition boundary
├── architecture/     ArchitectureFacade: configuration, analysis, report catalog
├── cli/              CliFacade: filesystem, processes, cache, CLI workflow
├── extraction/       ExtractionFacade: extractors and code-map assembly
├── implementation/   ImplementationFacade: manifest formats and documents
└── shared/           typed language-neutral contracts used across boundaries
```

## Processing flow

1. The CLI observes the requested source tree using an explicit `ScanPolicy`.
2. A registered extractor translates source files into Modwire's shared code model.
3. Modwire assembles the extracted declarations and relations into a `CodeMap`.
4. Architecture rules evaluate a `QueryableCodeMap` and produce report nodes.
5. Optional caches reuse extraction, code map, and report results only when their
   source and configuration identities still match.

Each extraction and report selects one language. The Code Map identifies the
extractor and its version for Python, PHP, TypeScript, Java and Ruby.

## Internal component boundaries

- `modwire.application` publishes the supported Python interface.
- `modwire.extraction` owns language registration and conversion into the shared code
  model.
- `modwire.shared` owns the language-neutral values exchanged between extraction,
  architecture analysis, caching, and implementation manifests.
- `modwire.architecture` owns configuration, rules, analysis, and reports.
- `modwire.implementation` serializes observed implementation facts with their source
  provenance.
- `modwire.cli` owns filesystem and process interaction, extractor transport, project
  initialization, rendering, and persistent cache storage.

`ModwireApplication.create()` composes these boundaries through Wireup. A consuming
application receives one public object and does not need to assemble internal
services or depend on their packages.
