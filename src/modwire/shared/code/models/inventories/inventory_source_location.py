from typing import Literal, Self

from pydantic import Field, model_validator

from ....values.models.value_model import ValueModel
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from .inventory_location_kind import InventoryLocationKind


class InventorySourceLocation(ValueModel):
    kind: Literal[InventoryLocationKind.SOURCE] = Field(
        default=InventoryLocationKind.SOURCE, description="Discriminator identifying the represented variant."
    )
    start_line: int = Field(description="First source line covered by the limitation, counted from one.")
    end_line: int = Field(description="Last source line covered by the limitation, counted from one.")

    @model_validator(mode="after")
    def validate_range(self) -> Self:
        if self.start_line < 1 or self.end_line < self.start_line:
            raise CodeValidationError(
                CodeViolation.INVALID_INVENTORY_SOURCE_RANGE, f"{self.start_line}:{self.end_line}"
            )
        return self
