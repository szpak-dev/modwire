from typing import Literal

from ..immutable_code_value import ImmutableCodeValue
from .source_declaration_payload_kind import SourceDeclarationPayloadKind


class SourceOrdinaryDeclarationPayload(ImmutableCodeValue):
    kind: Literal[SourceDeclarationPayloadKind.ORDINARY]
