from enum import StrEnum


class PipelineViolation(StrEnum):
    INVALID_PARALLEL_SIZE = "invalid_parallel_size"
    MISSING_REPORT = "missing_report"
    CONFIGURATION_ACCESS_FAILED = "configuration_access_failed"
    CONFIGURATION_PARSE_FAILED = "configuration_parse_failed"
    NON_NORMALIZED_FILE_PATH = "non_normalized_file_path"
    NON_CANONICAL_FILE_ENTRIES = "non_canonical_file_entries"
    INCOMPLETE_FILE_OBSERVATION = "incomplete_file_observation"
