import ast
import re
from dataclasses import dataclass
from functools import cached_property

from .....shared.code.models.sources.identity import FileId
from ...models.extractor_invariant_error import ExtractorInvariantError
from ...models.extractor_invariant_violation import ExtractorInvariantViolation


@dataclass(frozen=True)
class PythonSourceContext:
    source_id: FileId
    path: str
    sources_root: str
    content: str
    content_digest: str

    @cached_property
    def line_starts(self) -> tuple[int, ...]:
        return (0, *(match.end() for match in re.finditer(r"\r\n|\r|\n", self.content)))

    def source_segment(self, node: ast.expr) -> str:
        if node.end_lineno is None or node.end_col_offset is None:
            raise ExtractorInvariantError(ExtractorInvariantViolation.MISSING_AUTHORED_SOURCE_SYNTAX, self.path)
        start_line = node.lineno - 1
        end_line = node.end_lineno - 1
        first_end = self.line_starts[start_line + 1] if start_line + 1 < len(self.line_starts) else len(self.content)
        first = self.content[self.line_starts[start_line] : first_end].encode("utf-8")
        if start_line == end_line:
            return first[node.col_offset : node.end_col_offset].decode("utf-8")
        last_end = self.line_starts[end_line + 1] if end_line + 1 < len(self.line_starts) else len(self.content)
        last = self.content[self.line_starts[end_line] : last_end].encode("utf-8")
        return (
            first[node.col_offset :].decode("utf-8")
            + self.content[first_end : self.line_starts[end_line]]
            + last[: node.end_col_offset].decode("utf-8")
        )
