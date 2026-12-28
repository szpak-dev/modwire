from enum import StrEnum


class SourceTypeLimitationKind(StrEnum):
    UNSUPPORTED_SYNTAX = "unsupported_syntax"
    INVALID_TYPE_SYNTAX = "invalid_type_syntax"
    UNAVAILABLE_SYNTAX = "unavailable_syntax"
    CALLABLE_SIGNATURE_UNAVAILABLE = "callable_signature_unavailable"
    UNRESOLVED_MEMBER = "unresolved_member"
