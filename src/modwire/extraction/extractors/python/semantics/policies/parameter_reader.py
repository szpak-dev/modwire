import ast
from abc import ABC, abstractmethod
from dataclasses import dataclass

from wireup import injectable

from ......shared.code.models.callables.source_callable_kind import SourceCallableKind
from ......shared.code.models.callables.source_named_parameter_binding import SourceNamedParameterBinding
from ......shared.code.models.callables.source_parameter import SourceParameter
from ......shared.code.models.callables.source_parameter_binding_kind import SourceParameterBindingKind
from ......shared.code.models.callables.source_parameter_kind import SourceParameterKind
from ......shared.code.models.callables.source_unsupported_parameter import SourceUnsupportedParameter
from ...observations.callable_candidate import PythonCallableCandidate
from ..type_context import PythonTypeContext
from .parameter_metadata_reader import PythonParameterMetadataReader
from .source_type_reader import PythonSourceTypeReader


class PythonParameterReader(ABC):
    @abstractmethod
    def read(
        self, candidate: PythonCallableCandidate, kind: SourceCallableKind, context: PythonTypeContext
    ) -> tuple[SourceParameter | SourceUnsupportedParameter, ...]:
        raise NotImplementedError


@injectable(as_type=PythonParameterReader)
@dataclass(frozen=True)
class SyntaxParameterReader(PythonParameterReader):
    types: PythonSourceTypeReader
    metadata: PythonParameterMetadataReader

    def read(
        self, candidate: PythonCallableCandidate, kind: SourceCallableKind, context: PythonTypeContext
    ) -> tuple[SourceParameter | SourceUnsupportedParameter, ...]:
        arguments = candidate.node.args
        positional_count = len(arguments.posonlyargs) + len(arguments.args)
        required = positional_count - len(arguments.defaults)
        receiver = kind in (
            SourceCallableKind.INSTANCE_METHOD,
            SourceCallableKind.TYPE_METHOD,
            SourceCallableKind.CONSTRUCTOR,
        )
        ordered = [*arguments.posonlyargs, *arguments.args]
        if arguments.vararg is not None:
            ordered.append(arguments.vararg)
        keyword_start = len(ordered)
        ordered.extend(arguments.kwonlyargs)
        if arguments.kwarg is not None:
            ordered.append(arguments.kwarg)
        result: list[SourceParameter] = []
        for index, argument in enumerate(ordered):
            default: ast.expr | None = None
            if index < positional_count:
                if receiver and index == 0:
                    continue
                parameter_kind = (
                    SourceParameterKind.POSITIONAL_ONLY
                    if index < len(arguments.posonlyargs)
                    else SourceParameterKind.POSITIONAL_OR_NAMED
                )
                if index >= required:
                    default = arguments.defaults[index - required]
            elif argument is arguments.vararg:
                parameter_kind = SourceParameterKind.VARIADIC_POSITIONAL
            elif argument is arguments.kwarg:
                parameter_kind = SourceParameterKind.VARIADIC_NAMED
            else:
                parameter_kind = SourceParameterKind.NAMED_ONLY
                default = arguments.kw_defaults[index - keyword_start]
            result.append(
                SourceParameter(
                    kind=parameter_kind,
                    binding=SourceNamedParameterBinding(kind=SourceParameterBindingKind.NAMED, name=argument.arg),
                    default=self.metadata.default(default, context.source),
                    is_optional=default is not None or argument is arguments.vararg or argument is arguments.kwarg,
                    is_by_reference=False,
                    type=self.types.read(argument.annotation, context),
                )
            )
        return tuple(result)
