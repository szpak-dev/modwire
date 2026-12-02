from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .source_scope_kind import SourceScopeKind


class SourceFileScope(ImmutableCodeValue):
    kind: Literal[SourceScopeKind.FILE] = Field(
        default=SourceScopeKind.FILE, description="Discriminator identifying the represented variant."
    )
