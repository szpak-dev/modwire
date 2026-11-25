from typing import Annotated, Self

from pydantic import Field, model_validator

from ....values.models.value_reference import ValueReference
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..immutable_code_value import ImmutableCodeValue
from .callable_form import SourceCallableTypeForm
from .callable_parameter_mode import SourceCallableTypeParameterMode
from .composite_form import SourceCompositeTypeForm
from .kind import SourceTypeKind
from .named_form import SourceNamedTypeForm
from .state_form import SourceTypeStateForm
from .wildcard_bound_kind import SourceWildcardBoundKind
from .wildcard_form import SourceWildcardTypeForm


class SourceTypeNode(ImmutableCodeValue):
    form: Annotated[
        SourceNamedTypeForm
        | SourceCompositeTypeForm
        | SourceCallableTypeForm
        | SourceWildcardTypeForm
        | SourceTypeStateForm,
        Field(discriminator="kind"),
    ]
    children: tuple[Annotated["SourceTypeNode", ValueReference()], ...]

    @model_validator(mode="after")
    def validate_arity(self) -> Self:
        form = self.form
        count = len(self.children)
        valid = True
        if form.kind is SourceTypeKind.UNION or form.kind is SourceTypeKind.INTERSECTION:
            valid = count >= 2
        elif form.kind is SourceTypeKind.ARRAY or form.kind is SourceTypeKind.NULLABLE:
            valid = count == 1
        elif form.kind is SourceTypeKind.CALLABLE:
            if form.parameter_mode is SourceCallableTypeParameterMode.UNSPECIFIED:
                valid = not form.parameter_metadata and count == 1
            else:
                valid = count == len(form.parameter_metadata) + 1
        elif form.kind is SourceTypeKind.WILDCARD:
            valid = count == (0 if form.bound_kind is SourceWildcardBoundKind.UNBOUNDED else 1)
        elif form.kind is SourceTypeKind.ABSENT or form.kind is SourceTypeKind.UNSUPPORTED:
            valid = count == 0
        if not valid:
            raise CodeValidationError(CodeViolation.INVALID_TYPE_ARITY, form.kind.value)
        return self
