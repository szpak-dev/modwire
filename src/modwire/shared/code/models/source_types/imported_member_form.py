from contextvars import ContextVar
from typing import ClassVar, Literal, Self

from pydantic import Field, model_validator

from ..immutable_code_value import ImmutableCodeValue
from .kind import SourceTypeKind


class SourceImportedMemberTypeForm(ImmutableCodeValue):
    decoded_in_file: ClassVar[ContextVar[bool]] = ContextVar("modwire_decoded_imported_member")
    kind: Literal[SourceTypeKind.IMPORTED_MEMBER] = Field(description="An unproven member reached through an import.")
    import_index: int = Field(
        strict=True, ge=0, description="Zero-based position in the containing source file's imports."
    )
    owner_name: str = Field(min_length=1, description="Requested owner name before local aliasing.")
    member_name: str = Field(min_length=1, description="Member selected on the imported owner.")

    @model_validator(mode="after")
    def record_decoded_member(self) -> Self:
        if self.decoded_in_file.get(None) is False:
            self.decoded_in_file.set(True)
        return self
