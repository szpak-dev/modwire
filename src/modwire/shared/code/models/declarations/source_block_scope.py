from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .source_declaration_scope import SourceDeclarationScope
from .source_file_scope import SourceFileScope
from .source_scope_kind import SourceScopeKind


class SourceBlockScope(ImmutableCodeValue):
    kind: Literal[SourceScopeKind.BLOCK] = Field(
        default=SourceScopeKind.BLOCK, description="Discriminator identifying the represented variant."
    )
    container: SourceFileScope | SourceDeclarationScope = Field(
        discriminator="kind", description="File or declaration scope containing this lexical block."
    )
    start_utf8_offset: int = Field(ge=0, description="Zero-based inclusive UTF-8 byte offset where the block begins.")
    end_utf8_offset: int = Field(ge=0, description="Zero-based exclusive UTF-8 byte offset where the block ends.")
