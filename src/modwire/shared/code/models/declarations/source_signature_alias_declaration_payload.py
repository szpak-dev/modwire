from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .source_declaration_payload_kind import SourceDeclarationPayloadKind


class SourceSignatureAliasDeclarationPayload(ImmutableCodeValue):
    kind: Literal[SourceDeclarationPayloadKind.SIGNATURE_ALIAS] = Field(
        description="Discriminator identifying the represented variant."
    )
