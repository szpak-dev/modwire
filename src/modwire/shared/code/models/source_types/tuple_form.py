from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .kind import SourceTypeKind
from .tuple_element_mode import SourceTupleElementMode


class SourceTupleTypeForm(ImmutableCodeValue):
    kind: Literal[SourceTypeKind.TUPLE] = Field(description="Discriminator identifying a tuple type.")
    element_mode: SourceTupleElementMode = Field(
        description="Fixed ordered positions or zero or more repetitions of one element type."
    )
