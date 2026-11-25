from enum import StrEnum


class SourceTypeKind(StrEnum):
    NAMED = "named"
    UNION = "union"
    INTERSECTION = "intersection"
    ARRAY = "array"
    TUPLE = "tuple"
    NULLABLE = "nullable"
    CALLABLE = "callable"
    WILDCARD = "wildcard"
    ABSENT = "absent"
    UNSUPPORTED = "unsupported"
