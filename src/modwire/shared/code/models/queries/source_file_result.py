from pydantic import Field

from ....values.models.value_model import ValueModel
from ..sources.file_id import FileId
from ..sources.source_file import SourceFile


class SourceFileResult(ValueModel):
    source_id: FileId = Field(description="Canonical identity of the source file.")
    file: SourceFile = Field(description="Source file selected by the query.")
