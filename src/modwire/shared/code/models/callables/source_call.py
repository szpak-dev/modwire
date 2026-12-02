from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from ....values.models.string_reference import StringReference
from ....values.models.value_model import ValueModel
from ....values.models.value_reference import ValueReference
from ..declarations.declaration_identity import DeclarationIdentity
from ..sources.file_id import FileId
from .source_call_resolution import SourceCallResolution


@dataclass(slots=True, kw_only=True, config=ValueModel.model_config)
class SourceCall:
    """Observed call and its target resolution evidence."""

    source_callable_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Identity of the callable containing the call."
    )
    ordinal: int = Field(
        strict=True, ge=1, description="One-based occurrence ordinal within the owning source inventory."
    )
    target_callable_id: Annotated[DeclarationIdentity, ValueReference()] | None = Field(
        description="Resolved target callable identity, or None when unresolved."
    )
    source_id: Annotated[FileId, StringReference()] = Field(description="Canonical identity of the source file.")
    line: int = Field(description="Source line reported for this observation.")
    expression: str = Field(description="Source expression retained for this observation.")
    resolution: SourceCallResolution = Field(description="Resolution state of the observed dependency or call.")
    target_name: str = Field(description="Observed name of the called target.")

    def identity(self) -> str:
        return f"{self.source_callable_id.canonical()}::call:{self.ordinal}"
