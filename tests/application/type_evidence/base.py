import pytest

from ..base_test import ApplicationTestCase
from .examples import ExampleMaps


class TypeEvidenceCase(ApplicationTestCase):
    @pytest.fixture(scope="package")
    def examples(self) -> ExampleMaps:
        return ExampleMaps()
