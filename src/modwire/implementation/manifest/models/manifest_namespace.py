from pydantic import Field

from ....shared.code.models.declarations.source_namespace_kind import SourceNamespaceKind
from ....shared.values.models.value_model import ValueModel


class ManifestNamespace(ValueModel):
    kind: SourceNamespaceKind = Field(description="Discriminator identifying the represented variant.")
    qualified_name: str = Field(description="Qualified name within the source language and lexical scope.")
