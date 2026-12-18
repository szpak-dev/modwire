from dataclasses import dataclass, field

from .value_reuse import ValueReuse


@dataclass(slots=True)
class ValueFieldReuse[T]:
    reuse: ValueReuse[T]
    names: set[str] = field(default_factory=set[str])
