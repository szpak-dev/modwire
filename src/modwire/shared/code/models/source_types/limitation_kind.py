from enum import StrEnum


class SourceTypeLimitationKind(StrEnum):
    UNSUPPORTED_SYNTAX = "unsupported_syntax"
    INVALID_TYPE_SYNTAX = "invalid_type_syntax"
    UNAVAILABLE_SYNTAX = "unavailable_syntax"
    UNRESOLVED_MEMBER = "unresolved_member"
