from collections.abc import Mapping
from functools import cached_property
from typing import Annotated, Self

from pydantic import Field, model_validator

from ....values.models.value_reference import ValueReference
from ..callables.source_parameter_kind import SourceParameterKind
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..immutable_code_value import ImmutableCodeValue
from .callable_form import SourceCallableTypeForm
from .callable_parameter_mode import SourceCallableTypeParameterMode
from .composite_form import SourceCompositeTypeForm
from .enum_member_form import SourceEnumMemberTypeForm
from .imported_member_form import SourceImportedMemberTypeForm
from .kind import SourceTypeKind
from .named_form import SourceNamedTypeForm
from .state_form import SourceTypeStateForm
from .tuple_element_mode import SourceTupleElementMode
from .tuple_form import SourceTupleTypeForm
from .wildcard_bound_kind import SourceWildcardBoundKind
from .wildcard_form import SourceWildcardTypeForm


class SourceTypeNode(ImmutableCodeValue):
    form: Annotated[
        SourceNamedTypeForm
        | SourceEnumMemberTypeForm
        | SourceImportedMemberTypeForm
        | SourceCompositeTypeForm
        | SourceTupleTypeForm
        | SourceCallableTypeForm
        | SourceWildcardTypeForm
        | SourceTypeStateForm,
        Field(discriminator="kind"),
    ] = Field(description="Type-node form and its form-specific metadata.")
    children: tuple[Annotated["SourceTypeNode", ValueReference()], ...] = Field(
        description="Ordered child type nodes interpreted according to this node form."
    )

    @property
    def requires_limitation(self) -> bool:
        return self.form.kind is SourceTypeKind.UNSUPPORTED or self.form.kind is SourceTypeKind.IMPORTED_MEMBER

    @cached_property
    def required_limitation_paths(self) -> frozenset[tuple[int, ...]]:
        """Child-index paths that require explicit type limitations."""

        if not self.children:
            if self.requires_limitation:
                return frozenset(((),))
            return frozenset()
        required: set[tuple[int, ...]] = set()
        pending: list[tuple[SourceTypeNode, tuple[int, ...]]] = [(self, ())]
        while pending:
            node, path = pending.pop()
            form = node.form
            if node.requires_limitation:
                required.add(path)
            elif form.kind is SourceTypeKind.CALLABLE:
                for index, metadata in enumerate(form.parameter_metadata):
                    if metadata.kind is SourceParameterKind.UNSUPPORTED:
                        required.add((*path, index))
            pending.extend((child, (*path, index)) for index, child in enumerate(node.children))
        return frozenset(required)

    def model_copy(self, *, update: Mapping[str, object] | None = None, deep: bool = False) -> Self:
        copied = super().model_copy(update=update, deep=deep)
        if "required_limitation_paths" in copied.__dict__:
            del copied.required_limitation_paths
        return copied

    @model_validator(mode="after")
    def validate_arity(self) -> Self:
        form = self.form
        count = len(self.children)
        valid = True
        if form.kind is SourceTypeKind.UNION or form.kind is SourceTypeKind.INTERSECTION:
            valid = count >= 2
        elif form.kind is SourceTypeKind.ARRAY or form.kind is SourceTypeKind.NULLABLE:
            valid = count == 1
        elif form.kind is SourceTypeKind.TUPLE:
            valid = form.element_mode is SourceTupleElementMode.FIXED or count == 1
        elif form.kind is SourceTypeKind.CALLABLE:
            if form.parameter_mode is SourceCallableTypeParameterMode.UNSPECIFIED:
                valid = not form.parameter_metadata and count == 1
            else:
                valid = count == len(form.parameter_metadata) + 1
        elif form.kind is SourceTypeKind.WILDCARD:
            valid = count == (0 if form.bound_kind is SourceWildcardBoundKind.UNBOUNDED else 1)
        elif form.kind in (
            SourceTypeKind.NO_RESULT,
            SourceTypeKind.ABSENT,
            SourceTypeKind.UNSUPPORTED,
            SourceTypeKind.ENUM_MEMBER,
            SourceTypeKind.IMPORTED_MEMBER,
        ):
            valid = count == 0
        if not valid:
            raise CodeValidationError(CodeViolation.INVALID_TYPE_ARITY, form.kind.value)
        if count:
            for index, child in enumerate(self.children):
                if child.form.kind is SourceTypeKind.NO_RESULT and (
                    form.kind is not SourceTypeKind.CALLABLE or index != count - 1
                ):
                    raise CodeValidationError(CodeViolation.INVALID_NO_RESULT_POSITION, f"{form.kind.value}[{index}]")
        return self
