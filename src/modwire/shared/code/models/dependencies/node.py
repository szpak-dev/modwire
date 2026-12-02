from pydantic import Field

from ....values.models.value_model import ValueModel
from ..sources.file_id import FileId
from .node_kind import NodeKind


class Node(ValueModel):
    id: FileId = Field(description="Stable identity of this record.")
    kind: NodeKind = Field(default=NodeKind.FILE, description="Discriminator identifying the represented variant.")
