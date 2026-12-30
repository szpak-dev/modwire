from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class NativeSource:
    language: str
    valid: Path
    invalid: Path
    before: Path
    after: Path

    @property
    def suffix(self) -> str:
        return self.valid.suffix

    def path(self, stem: str) -> str:
        return f"{stem}{self.suffix}"

    @property
    def executable(self) -> str:
        return "node" if self.language == "typescript" else self.language
