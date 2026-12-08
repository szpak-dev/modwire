from typing import Self

from pydantic import Field, model_validator

from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..immutable_code_value import ImmutableCodeValue
from .inventory_limitation import InventoryLimitation
from .inventory_location_kind import InventoryLocationKind
from .inventory_source_location import InventorySourceLocation
from .inventory_status import InventoryStatus


class InventoryCoverage(ImmutableCodeValue):
    status: InventoryStatus = Field(description="Coverage status for the represented inventory or capability.")
    limitations: tuple[InventoryLimitation, ...] = Field(
        description="Explicit limitations affecting this observation; unresolved members require source-local coverage."
    )

    @model_validator(mode="after")
    def validate_state(self) -> Self:
        requires_limitations = (
            self.status is InventoryStatus.INCOMPLETE
            or self.status is InventoryStatus.UNSUPPORTED
            or self.status is InventoryStatus.UNOBSERVED
        )
        if requires_limitations != bool(self.limitations):
            raise CodeValidationError(CodeViolation.INVALID_INVENTORY_STATE, self.status.value)
        return self

    def validate_item_count(self, count: int) -> None:
        if count and (
            self.status is InventoryStatus.UNSUPPORTED
            or self.status is InventoryStatus.UNOBSERVED
            or self.status is InventoryStatus.NOT_APPLICABLE
        ):
            raise CodeValidationError(CodeViolation.INVALID_INVENTORY_ITEM_COUNT, self.status.value)

    def validate_unresolved_members(self, locations: tuple[InventorySourceLocation, ...]) -> None:
        """Require incomplete coverage localized to every unresolved member observation."""

        if not locations:
            return
        if self.status is not InventoryStatus.INCOMPLETE:
            raise CodeValidationError(CodeViolation.INVALID_INVENTORY_STATE, self.status.value)
        intervals = sorted(
            (limitation.location.start_line, limitation.location.end_line)
            for limitation in self.limitations
            if limitation.location.kind is InventoryLocationKind.SOURCE
        )
        position = 0
        covered_end = 0
        for start, end in sorted((location.start_line, location.end_line) for location in locations):
            while position < len(intervals) and intervals[position][0] <= start:
                covered_end = max(covered_end, intervals[position][1])
                position += 1
            if covered_end < end:
                raise CodeValidationError(CodeViolation.INVALID_INVENTORY_SOURCE_RANGE, f"{start}:{end}")
