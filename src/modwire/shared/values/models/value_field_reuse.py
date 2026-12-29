from dataclasses import dataclass, field

from .value_model import ValueModel
from .value_reuse import ValueReuse


@dataclass(slots=True)
class ValueFieldReuse[T]:
    reuse: ValueReuse[T]
    names: set[str] = field(default_factory=set[str])

    def retain[M: ValueModel](self, value: M) -> M:
        supplied = value.__pydantic_fields_set__
        names = self.names
        if names is supplied:
            return value
        if names != supplied:
            names = self.names = self.reuse.field_names(supplied)
        return value.reuse_fields(names)
