from enum import StrEnum


class PythonAccessorKind(StrEnum):
    ORDINARY = "ordinary"
    RESOLVED = "resolved"
    UNRESOLVED = "unresolved"
