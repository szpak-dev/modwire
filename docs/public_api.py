import sys
from types import SimpleNamespace
from typing import get_type_hints

from pydantic import BaseModel
from pydantic.dataclasses import is_pydantic_dataclass
from sphinx.application import Sphinx
from sphinx.ext.autodoc import Options
from sphinx.util.typing import stringify_annotation

from modwire import application


class PublicFieldDocumentation:
    def __init__(self) -> None:
        self.record_fields: set[str] = {
            field_name
            for name in application.__all__
            for record in (vars(application)[name],)
            if is_pydantic_dataclass(record)
            for field_name in record.__pydantic_fields__
        }

    def process(self, app: Sphinx, what: str, name: str, obj: object, options: Options, lines: list[str]) -> None:
        if what != "class" or not isinstance(obj, type):
            return
        if issubclass(obj, BaseModel):
            fields = obj.model_fields
        elif is_pydantic_dataclass(obj):
            fields = obj.__pydantic_fields__
        else:
            return
        annotations = get_type_hints(
            SimpleNamespace(__annotations__={name: field.annotation for name, field in fields.items()}),
            globalns=vars(sys.modules[obj.__module__]),
        )
        for field_name, field in fields.items():
            description = field.description
            if not description:
                raise ValueError(f"{name}.{field_name} requires a public field description")
            lines.extend(
                [
                    "",
                    f":ivar {field_name}: {description}",
                    f":vartype {field_name}: ``{stringify_annotation(annotations[field_name])}``",
                ]
            )

    def skip_field(self, app: Sphinx, what: str, name: str, obj: object, skip: bool, options: Options) -> bool | None:
        if what == "class" and name in self.record_fields and not callable(obj):
            return True
        return None


def setup(app: Sphinx) -> dict[str, bool]:
    documentation = PublicFieldDocumentation()
    app.connect("autodoc-process-docstring", documentation.process)
    app.connect("autodoc-skip-member", documentation.skip_field)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
