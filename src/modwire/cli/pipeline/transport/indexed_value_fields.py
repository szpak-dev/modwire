from ....shared.code.models.immutable_code_record import ImmutableCodeRecord
from ....shared.code.models.immutable_code_value import ImmutableCodeValue
from ....shared.values.models.value_model import ValueModel
from ....shared.values.models.value_reuse import ValueReuse


class IndexedValueFields:
    def __init__(self, reuse: ValueReuse[ImmutableCodeValue | ImmutableCodeRecord]) -> None:
        self.reuse = reuse
        self.fields: set[str] = set()

    def retain[T: ValueModel](self, value: T) -> T:
        supplied = value.__pydantic_fields_set__
        previous = self.fields
        if previous != supplied:
            previous = self.reuse.field_names(supplied)
            self.fields = previous
        return value.reuse_fields(previous)
