from pydantic import Field

from ....values.models.value_model import ValueModel
from ..dependencies.edge import Edge
from ..sources.source_file import SourceFile


class DependencyEdgeResult(ValueModel):
    edge: Edge = Field(description="Dependency edge selected by the query.")
    source_file: SourceFile | None = Field(description="Source file at the edge origin, or None when unavailable.")
    target_file: SourceFile | None = Field(description="Resolved target source file, or None when unavailable.")
