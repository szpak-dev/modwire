from pydantic import Field

from .boundaries_config import BoundariesConfig
from .configuration_value import ConfigurationValue
from .shape_config import ShapeConfig


class ArchitectureConfig(ConfigurationValue):
    excluded_patterns: tuple[str, ...] = Field(default=(), description="Glob patterns excluded from source traversal.")
    boundaries: BoundariesConfig = Field(
        default_factory=BoundariesConfig,
        description="Configuration governing tags, boundary rules, and dependency flow.",
    )
    shape: ShapeConfig = Field(description="Configuration governing structural rules and their realms.")
