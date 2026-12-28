from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .kind import SourceTypeKind


class SourceTypeStateForm(ImmutableCodeValue):
    kind: Literal[SourceTypeKind.ABSENT, SourceTypeKind.UNSUPPORTED, SourceTypeKind.NO_RESULT] = Field(
        description="Discriminator identifying the represented variant."
    )
