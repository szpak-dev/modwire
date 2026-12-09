from enum import StrEnum


class FixtureRole(StrEnum):
    EXTENSIONS = "extensions"
    GAPS = "gaps"
    TYPES = "types"
    PARAMETERS = "parameters"
    STRUCTURAL = "structural"
    TUPLE_ENUM = "tuple_enum"
    COMPUTED_PROPERTIES = "computed_properties"
