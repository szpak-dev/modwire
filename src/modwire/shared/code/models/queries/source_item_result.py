from pydantic import Field

from .source_file_result import SourceFileResult


class SourceItemResult[SourceItem](SourceFileResult):
    item: SourceItem = Field(description="Source item selected by the query.")
