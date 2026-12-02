from pydantic import Field

from ....values.models.value_model import ValueModel
from ..dependencies.node import Node
from ..sources.file_id import FileId
from ..sources.source_file import SourceFile


class DependencyNodeResult(ValueModel):
    node_id: FileId = Field(description="Canonical identity of the selected dependency node.")
    node: Node = Field(description="Dependency node selected by the query.")
    file: SourceFile | None = Field(description="Source file represented by the node, or None when unavailable.")
