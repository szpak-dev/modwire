# Public API

```{eval-rst}
.. automodule:: modwire.application
   :members:
   :imported-members:
   :member-order: bysource
   :exclude-members: model_config, model_copy
```

## Supporting types

```{eval-rst}
.. autoclass:: modwire.architecture.config.models.architecture_config.ArchitectureConfig

.. autoclass:: modwire.architecture.report.models.report_catalog.ReportCatalog

.. autoclass:: modwire.architecture.report.models.report_node.ReportNode

.. autoclass:: modwire.shared.code.models.sources.identity_kind.IdentityKind

.. py:class:: modwire.architecture.facade.ArchitectureFacade

   Architecture configuration, analysis, and report facade.

.. py:class:: modwire.cli.facade.CliFacade

   Filesystem, extractor process, and cache facade.

.. py:class:: modwire.extraction.facade.ExtractionFacade

   Language registration and source extraction facade.

.. py:class:: modwire.implementation.facade.ImplementationFacade

   Implementation manifest production and reading facade.

```

## Generic type parameters

```{eval-rst}
.. py:currentmodule:: None

.. py:data:: Result

   Value type carried by ``CachedResult[Result]``.

.. py:data:: T

   Item type retained by ``QueryBuilder[T]`` and its filters.

.. py:data:: SourceItem

   Source observation type carried by ``SourceItemResult[SourceItem]``.
```
