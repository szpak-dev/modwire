from pydantic import Field

from ....values.models.value_model import ValueModel


class ScanPolicy(ValueModel):
    """Caller-owned filesystem traversal policy with exclusions and opt-in directory-symlink following."""

    excluded_patterns: tuple[str, ...] = Field(
        default=(), description="Glob patterns excluded from filesystem traversal."
    )
    follow_symlinks: bool = Field(
        default=False,
        description="Whether traversal follows directory symlinks. File symlinks retain their root-relative alias.",
    )
