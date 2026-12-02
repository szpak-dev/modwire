from typing import Any

from pydantic import Field, computed_field, model_serializer

from ....shared.values.models.value_model import ValueModel
from .report_descriptor import ReportDescriptor
from .report_metadata import ReportMetadata


class ReportNode(ValueModel):
    report_id: str = Field(description="Stable identifier used to select this report.")
    report_title: str = Field(description="Display title of the report.")
    report_description: str = Field(default="", description="Description of the report purpose.")
    report_path: str = Field(default="", description="Path at which the report is nested in rendered output.")
    report_order: int = Field(default=100, description="Sort position used to order reports.")
    report_children: tuple[type["ReportNode"], ...] = Field(
        default=(), exclude=True, description="Child report types declared by this report."
    )

    @computed_field
    @property
    def metadata(self) -> ReportMetadata:
        return ReportDescriptor(report_type=type(self)).metadata()

    @model_serializer(mode="wrap")
    def serialize_report_node(self, handler: Any) -> dict[str, Any]:
        payload = handler(self)
        for field_name in (
            "report_id",
            "report_title",
            "report_description",
            "report_path",
            "report_order",
            "report_children",
        ):
            payload.pop(field_name, None)
        return payload
