from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from ....values.models.string_reference import StringReference
from ....values.models.value_model import ValueModel
from ..immutable_code_record import ImmutableCodeRecord
from ..sources.file_id import FileId
from .declaration_family import DeclarationFamily


@dataclass(slots=True, kw_only=True, config=ValueModel.model_config)
class DeclarationIdentity(ImmutableCodeRecord):
    """Identity of a declaration in one exact source capture."""

    source_id: Annotated[FileId, StringReference()] = Field(description="Canonical identity of the source file.")
    family: DeclarationFamily = Field(description="Category to which this identity or relationship belongs.")
    qualified_name: str = Field(
        min_length=1, description="Qualified name within the source language and lexical scope."
    )
    ordinal: int = Field(ge=1, description="One-based declaration occurrence ordinal in its source capture.")
    content_digest: Annotated[str, StringReference()] = Field(
        pattern=r"^[0-9a-f]{64}$", description="SHA-256 digest of the exact source content."
    )

    def __hash__(self) -> int:
        return hash(self.source_id) ^ self.ordinal

    def canonical(self) -> str:
        """Return the identity of a declaration in one exact source capture."""

        return f"{self.source_id}@{self.content_digest}::{self.family}:{self.ordinal}:{self.qualified_name}"
