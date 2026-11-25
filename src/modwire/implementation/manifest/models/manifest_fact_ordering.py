import json
from dataclasses import dataclass
from functools import cached_property, singledispatchmethod

from pydantic import TypeAdapter
from wireup import injectable

from ....shared.code.models.callables.source_call import SourceCall
from ....shared.values.models.value_model import ValueModel


@injectable
@dataclass(frozen=True)
class ManifestFactOrdering:
    @cached_property
    def calls(self) -> TypeAdapter[SourceCall]:
        return TypeAdapter(SourceCall)

    @singledispatchmethod
    def document(self, value: ValueModel) -> object:
        return value.model_dump(mode="json")

    @document.register
    def call_document(self, value: SourceCall) -> object:
        return self.calls.dump_python(value, mode="json")

    def key(self, value: ValueModel | SourceCall) -> str:
        document = self.document(value)
        return json.dumps(document, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
