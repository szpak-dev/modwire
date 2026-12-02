from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .kind import SourceTypeKind
from .wildcard_bound_kind import SourceWildcardBoundKind


class SourceWildcardTypeForm(ImmutableCodeValue):
    kind: Literal[SourceTypeKind.WILDCARD] = Field(description="Discriminator identifying the represented variant.")
    bound_kind: SourceWildcardBoundKind = Field(
        description="Relationship between the type parameter or wildcard and its bounds."
    )
