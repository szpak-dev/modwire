import ast
from dataclasses import dataclass
from functools import cached_property, singledispatchmethod

from wireup import injectable

from ......shared.code.models.callables.source_anonymous_parameter_binding import SourceAnonymousParameterBinding
from ......shared.code.models.callables.source_authored_parameter_default import SourceAuthoredParameterDefault
from ......shared.code.models.callables.source_default_kind import SourceDefaultKind
from ......shared.code.models.callables.source_no_parameter_default import SourceNoParameterDefault
from ......shared.code.models.callables.source_parameter_binding_kind import SourceParameterBindingKind
from ......shared.code.models.callables.source_parameter_kind import SourceParameterKind
from ......shared.code.models.callables.source_parameter_metadata import SourceParameterMetadata
from ....models.extractor_invariant_error import ExtractorInvariantError
from ....models.extractor_invariant_violation import ExtractorInvariantViolation
from ...observations.source_context import PythonSourceContext


@injectable
@dataclass(frozen=True)
class PythonParameterMetadataReader:
    @cached_property
    def no_default(self) -> SourceNoParameterDefault:
        return SourceNoParameterDefault(kind=SourceDefaultKind.ABSENT)

    @cached_property
    def anonymous_positional(self) -> SourceParameterMetadata:
        return SourceParameterMetadata(
            kind=SourceParameterKind.POSITIONAL_ONLY,
            binding=SourceAnonymousParameterBinding(kind=SourceParameterBindingKind.ANONYMOUS),
            default=self.no_default,
            is_optional=False,
            is_by_reference=False,
        )

    def default(
        self, expression: ast.expr | None, context: PythonSourceContext
    ) -> SourceNoParameterDefault | SourceAuthoredParameterDefault:
        if expression is None:
            return self.no_default
        syntax = context.source_segment(expression)
        return SourceAuthoredParameterDefault(kind=SourceDefaultKind.AUTHORED, expression=syntax)

    @singledispatchmethod
    def callable_type(self, expression: ast.expr, context: PythonSourceContext) -> tuple[SourceParameterMetadata, ...]:
        raise ExtractorInvariantError(ExtractorInvariantViolation.MISSING_AUTHORED_SOURCE_SYNTAX, context.path)

    @callable_type.register
    def callable_list(self, expression: ast.List, context: PythonSourceContext) -> tuple[SourceParameterMetadata, ...]:
        return tuple(self.anonymous_positional for _ in expression.elts)
