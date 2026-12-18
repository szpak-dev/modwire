from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .kind import SourceTypeKind


class SourceImportedMemberTypeForm(ImmutableCodeValue):
    kind: Literal[SourceTypeKind.IMPORTED_MEMBER] = Field(description="An unproven member reached through an import.")
    import_index: int = Field(ge=0, description="Zero-based position in the containing source file's imports.")
    owner_name: str = Field(min_length=1, description="Requested owner name before local aliasing.")
    member_name: str = Field(min_length=1, description="Member selected on the imported owner.")
