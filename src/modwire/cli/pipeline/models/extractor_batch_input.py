from ....shared.code.models.sources.file_id import FileId
from ....shared.values.models.value_model import ValueModel


class ExtractorBatchInput(ValueModel):
    paths: dict[FileId, str]
