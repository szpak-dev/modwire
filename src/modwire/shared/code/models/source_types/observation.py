from typing import Annotated, Self

from pydantic import Field, model_validator

from ....values.models.value_reference import ValueReference
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..immutable_code_value import ImmutableCodeValue
from .imported_member_form import SourceImportedMemberTypeForm
from .kind import SourceTypeKind
from .limitation import SourceTypeLimitation
from .limitation_kind import SourceTypeLimitationKind
from .node import SourceTypeNode


class SourceTypeObservation(ImmutableCodeValue):
    root: Annotated[SourceTypeNode, ValueReference()] = Field(description="Root node of the observed type expression.")
    limitations: tuple[SourceTypeLimitation, ...] = Field(
        description="Explicit limitations affecting the completeness of this observation."
    )

    @model_validator(mode="after")
    def validate_limitations(self) -> Self:
        if not self.limitations and not self.root.children and not self.root.requires_limitation:
            return self
        required = self.root.required_limitation_paths
        if not required and not self.limitations:
            return self
        observed: set[tuple[int, ...]] = set()
        signatures: set[tuple[int, ...]] = set()
        for item in self.limitations:
            if item.reason is SourceTypeLimitationKind.CALLABLE_SIGNATURE_UNAVAILABLE:
                node = self.node_at(item.node_path)
                if node.form.kind is not SourceTypeKind.NAMED or node.children or item.node_path in signatures:
                    raise CodeValidationError(CodeViolation.INVALID_TYPE_LIMITATION, str(item.node_path))
                signatures.add(item.node_path)
            else:
                observed.add(item.node_path)
        if not observed.issubset(required):
            raise CodeValidationError(CodeViolation.INVALID_TYPE_LIMITATION, str(observed - required))
        if not required.issubset(observed):
            raise CodeValidationError(CodeViolation.MISSING_TYPE_LIMITATION, str(required - observed))
        imported_paths: set[tuple[int, ...]] = set()
        for limitation in self.limitations:
            form = self.node_at(limitation.node_path).form
            if form.kind is SourceTypeKind.IMPORTED_MEMBER:
                if (
                    limitation.reason is not SourceTypeLimitationKind.UNRESOLVED_MEMBER
                    or limitation.node_path in imported_paths
                ):
                    raise CodeValidationError(CodeViolation.INVALID_TYPE_LIMITATION, str(limitation.node_path))
                imported_paths.add(limitation.node_path)
            elif limitation.reason is SourceTypeLimitationKind.UNRESOLVED_MEMBER:
                raise CodeValidationError(CodeViolation.INVALID_TYPE_LIMITATION, str(limitation.node_path))
        return self

    def node_at(self, path: tuple[int, ...]) -> SourceTypeNode:
        node = self.root
        for index in path:
            if index < 0 or index >= len(node.children):
                raise CodeValidationError(CodeViolation.INVALID_TYPE_LIMITATION, str(path))
            node = node.children[index]
        return node

    def imported_members(self) -> dict[tuple[int, ...], SourceImportedMemberTypeForm]:
        return {
            item.node_path: form
            for item in self.limitations
            if item.reason is SourceTypeLimitationKind.UNRESOLVED_MEMBER
            and (form := self.node_at(item.node_path).form).kind is SourceTypeKind.IMPORTED_MEMBER
        }
