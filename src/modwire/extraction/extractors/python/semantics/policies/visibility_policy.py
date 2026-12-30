from abc import ABC, abstractmethod
from dataclasses import dataclass
from functools import cached_property

from wireup import injectable

from ......shared.code.models.declarations.source_conventional_visibility import SourceConventionalVisibility
from ......shared.code.models.declarations.source_visibility import SourceVisibility
from ......shared.code.models.declarations.source_visibility_convention_kind import SourceVisibilityConventionKind


class PythonVisibilityPolicy(ABC):
    @cached_property
    def conventions(self) -> dict[SourceVisibility, SourceConventionalVisibility]:
        return {
            value: SourceConventionalVisibility(kind=SourceVisibilityConventionKind.NAMING, value=value)
            for value in SourceVisibility
        }

    def convention(self, name: str) -> SourceConventionalVisibility:
        return self.conventions[self.classify(name)]

    @abstractmethod
    def classify(self, name: str) -> SourceVisibility:
        raise NotImplementedError


@injectable(as_type=PythonVisibilityPolicy)
@dataclass(frozen=True)
class NameVisibilityPolicy(PythonVisibilityPolicy):
    def classify(self, name: str) -> SourceVisibility:
        if not name.startswith("_"):
            return SourceVisibility.PUBLIC
        if not name.startswith("__"):
            return SourceVisibility.PROTECTED
        return SourceVisibility.PUBLIC if name.endswith("__") else SourceVisibility.PRIVATE
