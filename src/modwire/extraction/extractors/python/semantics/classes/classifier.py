from abc import ABC, abstractmethod
from collections.abc import Hashable, Mapping
from dataclasses import dataclass

from wireup import injectable

from ......shared.code.models.declarations.declaration_family import DeclarationFamily
from ....models.extractor_invariant_error import ExtractorInvariantError
from ....models.extractor_invariant_violation import ExtractorInvariantViolation
from ...observations.class_candidate import PythonClassCandidate
from ..type_context import PythonTypeContext


class PythonClassRule(ABC):
    @property
    @abstractmethod
    def order(self) -> int:
        raise NotImplementedError

    @abstractmethod
    def applies(self, candidate: PythonClassCandidate, context: PythonTypeContext) -> bool:
        raise NotImplementedError

    @abstractmethod
    def classify(self, candidate: PythonClassCandidate) -> DeclarationFamily:
        raise NotImplementedError


class PythonClassClassifier(ABC):
    @abstractmethod
    def classify(self, candidate: PythonClassCandidate, context: PythonTypeContext) -> DeclarationFamily:
        raise NotImplementedError


@injectable(as_type=PythonClassClassifier)
@dataclass(frozen=True)
class OrderedPythonClassClassifier(PythonClassClassifier):
    rules: Mapping[Hashable, PythonClassRule]

    def classify(self, candidate: PythonClassCandidate, context: PythonTypeContext) -> DeclarationFamily:
        for rule in sorted(self.rules.values(), key=lambda item: item.order):
            if rule.applies(candidate, context):
                return rule.classify(candidate)
        raise ExtractorInvariantError(ExtractorInvariantViolation.UNCLASSIFIED_CLASS, candidate.node.name)
