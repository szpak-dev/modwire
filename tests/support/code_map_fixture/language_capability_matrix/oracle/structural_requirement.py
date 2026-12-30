from pydantic import AliasPath, Field, JsonValue, TypeAdapter
from pydantic_core import PydanticUndefined

from modwire.application import SourceFile

from ...fixture_model import FixtureModel


class StructuralRequirement(FixtureModel):
    requirement: str = Field(pattern=r"\S")
    fields: dict[str, JsonValue] = Field(min_length=1)

    def observe(self, source: SourceFile) -> dict[str, JsonValue]:
        document = source.model_dump(mode="json")
        observed: dict[str, JsonValue] = {}
        for path in self.fields:
            root, *segments = path.split(".")
            selector = AliasPath(root, *(int(part) if part.isdecimal() else part for part in segments))
            value = selector.search_dict_for_path(document)
            if value is not PydanticUndefined:
                observed[path] = TypeAdapter[JsonValue](JsonValue).validate_python(value)
        return observed
