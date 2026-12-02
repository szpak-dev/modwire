from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .source_declaration_payload_kind import SourceDeclarationPayloadKind


class SourceOrdinaryDeclarationPayload(ImmutableCodeValue):
    kind: Literal[SourceDeclarationPayloadKind.ORDINARY] = Field(
        description="Discriminator identifying the represented variant."
    )
