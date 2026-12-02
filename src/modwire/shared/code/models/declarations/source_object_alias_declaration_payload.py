from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .source_declaration_payload_kind import SourceDeclarationPayloadKind


class SourceObjectAliasDeclarationPayload(ImmutableCodeValue):
    kind: Literal[SourceDeclarationPayloadKind.OBJECT_ALIAS] = Field(
        description="Discriminator identifying the represented variant."
    )
