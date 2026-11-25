from typing import Annotated, Self

from pydantic import model_validator

from ....values.models.value_reference import ValueReference
from ..callables.source_parameter_kind import SourceParameterKind
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..immutable_code_value import ImmutableCodeValue
from .kind import SourceTypeKind
from .limitation import SourceTypeLimitation
from .node import SourceTypeNode


class SourceTypeObservation(ImmutableCodeValue):
    root: Annotated[SourceTypeNode, ValueReference()]
    limitations: tuple[SourceTypeLimitation, ...]

    @model_validator(mode="after")
    def validate_limitations(self) -> Self:
        required: set[tuple[int, ...]] = set()
        paths: set[tuple[int, ...]] = set()
        pending: list[tuple[SourceTypeNode, tuple[int, ...]]] = [(self.root, ())]
        while pending:
            node, path = pending.pop()
            paths.add(path)
            form = node.form
            if form.kind is SourceTypeKind.UNSUPPORTED:
                required.add(path)
            elif form.kind is SourceTypeKind.CALLABLE:
                for index, metadata in enumerate(form.parameter_metadata):
                    if metadata.kind is SourceParameterKind.UNSUPPORTED:
                        required.add((*path, index))
            pending.extend((child, (*path, index)) for index, child in enumerate(node.children))
        observed = {item.node_path for item in self.limitations}
        if not observed.issubset(paths) or not observed.issubset(required):
            raise CodeValidationError(CodeViolation.INVALID_TYPE_LIMITATION, str(observed - required))
        if not required.issubset(observed):
            raise CodeValidationError(CodeViolation.MISSING_TYPE_LIMITATION, str(required - observed))
        return self
