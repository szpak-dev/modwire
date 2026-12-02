from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .source_default_kind import SourceDefaultKind


class SourceNoParameterDefault(ImmutableCodeValue):
    kind: Literal[SourceDefaultKind.ABSENT] = Field(description="Discriminator identifying the represented variant.")
