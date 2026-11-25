from abc import ABC, abstractmethod
from dataclasses import dataclass

from wireup import injectable

from ......shared.code.models.callables.source_callable_kind import SourceCallableKind
from ......shared.code.models.callables.source_parameter import SourceParameter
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
        arguments = self.metadata.arguments(candidate)
        metadata = self.metadata.read(candidate, context.source)
        parameters = tuple(
            SourceParameter(
                kind=item.kind,
                binding=item.binding,
                default=item.default,
                is_optional=item.is_optional,
                is_by_reference=item.is_by_reference,
                type=self.types.read(argument.annotation, context),
            )
            for argument, item in zip(arguments, metadata, strict=True)
        )
        if (
            kind in (SourceCallableKind.INSTANCE_METHOD, SourceCallableKind.TYPE_METHOD, SourceCallableKind.CONSTRUCTOR)
            and candidate.node.args.posonlyargs + candidate.node.args.args
        ):
            return parameters[1:]
        return parameters
