import ast
from dataclasses import dataclass
from functools import singledispatchmethod

from wireup import injectable

from ......shared.code.models.callables.source_anonymous_parameter_binding import SourceAnonymousParameterBinding
from ......shared.code.models.callables.source_authored_parameter_default import SourceAuthoredParameterDefault
from ......shared.code.models.callables.source_default_kind import SourceDefaultKind
from ......shared.code.models.callables.source_named_parameter_binding import SourceNamedParameterBinding
from ......shared.code.models.callables.source_no_parameter_default import SourceNoParameterDefault
from ......shared.code.models.callables.source_parameter_binding_kind import SourceParameterBindingKind
from ......shared.code.models.callables.source_parameter_kind import SourceParameterKind
from ......shared.code.models.callables.source_parameter_metadata import SourceParameterMetadata
from ....models.extractor_invariant_error import ExtractorInvariantError
from ....models.extractor_invariant_violation import ExtractorInvariantViolation
from ...observations.callable_candidate import PythonCallableCandidate
from ...observations.source_context import PythonSourceContext


@injectable
@dataclass(frozen=True)
class PythonParameterMetadataReader:
    def read(
        self, candidate: PythonCallableCandidate, context: PythonSourceContext
    ) -> tuple[SourceParameterMetadata, ...]:
        arguments = candidate.node.args
        positional = (*arguments.posonlyargs, *arguments.args)
        required = len(positional) - len(arguments.defaults)
        result: list[SourceParameterMetadata] = []
        for index, argument in enumerate(positional):
            default = arguments.defaults[index - required] if index >= required else None
            result.append(
                self.parameter(
                    argument,
                    SourceParameterKind.POSITIONAL_ONLY
                    if index < len(arguments.posonlyargs)
                    else SourceParameterKind.POSITIONAL_OR_NAMED,
                    default,
                    default is not None,
                    context,
                )
            )
        if arguments.vararg is not None:
            result.append(
                self.parameter(arguments.vararg, SourceParameterKind.VARIADIC_POSITIONAL, None, True, context)
            )
        result.extend(
            self.parameter(argument, SourceParameterKind.NAMED_ONLY, default, default is not None, context)
            for argument, default in zip(arguments.kwonlyargs, arguments.kw_defaults, strict=True)
        )
        if arguments.kwarg is not None:
            result.append(self.parameter(arguments.kwarg, SourceParameterKind.VARIADIC_NAMED, None, True, context))
        return tuple(result)

    def parameter(
        self,
        argument: ast.arg,
        kind: SourceParameterKind,
        default: ast.expr | None,
        optional: bool,
        context: PythonSourceContext,
    ) -> SourceParameterMetadata:
        if kind is SourceParameterKind.UNSUPPORTED:
            raise ExtractorInvariantError(ExtractorInvariantViolation.MISSING_AUTHORED_SOURCE_SYNTAX, context.path)
        return SourceParameterMetadata(
            kind=kind,
            binding=SourceNamedParameterBinding(kind=SourceParameterBindingKind.NAMED, name=argument.arg),
            default=self.default(default, context),
            is_optional=optional,
            is_by_reference=False,
        )

    def default(
        self, expression: ast.expr | None, context: PythonSourceContext
    ) -> SourceNoParameterDefault | SourceAuthoredParameterDefault:
        if expression is None:
            return SourceNoParameterDefault(kind=SourceDefaultKind.ABSENT)
        syntax = context.source_segment(expression)
        return SourceAuthoredParameterDefault(kind=SourceDefaultKind.AUTHORED, expression=syntax)

    def arguments(self, candidate: PythonCallableCandidate) -> tuple[ast.arg, ...]:
        arguments = candidate.node.args
        result = [*arguments.posonlyargs, *arguments.args]
        if arguments.vararg is not None:
            result.append(arguments.vararg)
        result.extend(arguments.kwonlyargs)
        if arguments.kwarg is not None:
            result.append(arguments.kwarg)
        return tuple(result)

    @singledispatchmethod
    def callable_type(self, expression: ast.expr, context: PythonSourceContext) -> tuple[SourceParameterMetadata, ...]:
        raise ExtractorInvariantError(ExtractorInvariantViolation.MISSING_AUTHORED_SOURCE_SYNTAX, context.path)

    @callable_type.register
    def callable_list(self, expression: ast.List, context: PythonSourceContext) -> tuple[SourceParameterMetadata, ...]:
        return tuple(
            SourceParameterMetadata(
                kind=SourceParameterKind.POSITIONAL_ONLY,
                binding=SourceAnonymousParameterBinding(kind=SourceParameterBindingKind.ANONYMOUS),
                default=SourceNoParameterDefault(kind=SourceDefaultKind.ABSENT),
                is_optional=False,
                is_by_reference=False,
            )
            for _ in expression.elts
        )
