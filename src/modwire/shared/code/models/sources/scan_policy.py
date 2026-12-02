from pydantic import Field

from ....values.models.value_model import ValueModel


class ScanPolicy(ValueModel):
    """Caller-owned filesystem traversal policy with explicit exclusions and opt-in symlink following."""

    excluded_patterns: tuple[str, ...] = Field(default=(), description="Glob patterns excluded from source traversal.")
    follow_symlinks: bool = Field(default=False, description="Whether source traversal follows symbolic links.")
