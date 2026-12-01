import ast
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal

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
        positional = (*arguments.posonlyargs, *arguments.args)
        required = len(positional) - len(arguments.defaults)
        receiver = kind in (
            SourceCallableKind.INSTANCE_METHOD,
            SourceCallableKind.TYPE_METHOD,
            SourceCallableKind.CONSTRUCTOR,
        )
        result: list[SourceParameter] = []
        for index in range(int(receiver), len(positional)):
            default = arguments.defaults[index - required] if index >= required else None
            result.append(
                self.parameter(
                    positional[index],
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
        kind: Literal[
            SourceParameterKind.POSITIONAL_ONLY,
            SourceParameterKind.POSITIONAL_OR_NAMED,
            SourceParameterKind.NAMED_ONLY,
            SourceParameterKind.VARIADIC_POSITIONAL,
            SourceParameterKind.VARIADIC_NAMED,
        ],
        default: ast.expr | None,
        optional: bool,
        context: PythonTypeContext,
    ) -> SourceParameter:
        return SourceParameter(
            kind=kind,
            binding=SourceNamedParameterBinding(kind=SourceParameterBindingKind.NAMED, name=argument.arg),
            default=self.metadata.default(default, context.source),
            is_optional=optional,
            is_by_reference=False,
            type=self.types.read(argument.annotation, context),
        )
