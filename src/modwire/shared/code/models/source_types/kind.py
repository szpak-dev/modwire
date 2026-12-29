from enum import StrEnum


class SourceTypeKind(StrEnum):
    NAMED = "named"
    ENUM_MEMBER = "enum_member"
    IMPORTED_MEMBER = "imported_member"
    UNION = "union"
    INTERSECTION = "intersection"
    ARRAY = "array"
    TUPLE = "tuple"
    NULLABLE = "nullable"
    CALLABLE = "callable"
    WILDCARD = "wildcard"
    NO_RESULT = "no_result"
    ABSENT = "absent"
    UNSUPPORTED = "unsupported"
