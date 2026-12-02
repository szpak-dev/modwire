from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .source_visibility import SourceVisibility
from .source_visibility_convention_kind import SourceVisibilityConventionKind


class SourceConventionalVisibility(ImmutableCodeValue):
    kind: Literal[SourceVisibilityConventionKind.NAMING] = Field(
        description="Discriminator identifying the represented variant."
    )
    value: SourceVisibility = Field(description="Value carried by this result.")
