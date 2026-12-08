from enum import StrEnum


class SourceMemberRelationKind(StrEnum):
    GETTER_OF = "getter_of"
    SETTER_OF = "setter_of"
    PROPERTY_CANDIDATE = "property_candidate"
