from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .source_visibility_convention_kind import SourceVisibilityConventionKind


class SourceNoVisibilityConvention(ImmutableCodeValue):
    kind: Literal[SourceVisibilityConventionKind.ABSENT] = Field(
        description="Discriminator identifying the represented variant."
    )
