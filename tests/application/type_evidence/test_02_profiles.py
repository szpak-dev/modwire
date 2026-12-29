import pytest

from modwire.application import CapabilityStatus, FactCapability, ScanPolicy, SourceTypeKind

from .base import TypeEvidenceCase
from .examples import ExampleMaps


class TestProfiles(TypeEvidenceCase):
    @pytest.mark.parametrize(
        "language,supported,partial,ordered,unspecified,fixed,repeated,bounds,arguments",
        (
            (
                "python",
                "union tuple nullable no_result",
                "named enum_member imported_member callable",
                "supported",
                "supported",
                "supported",
                "supported",
                "unsupported",
                "partial",
            ),
            (
                "typescript",
                "union intersection array no_result",
                "named enum_member tuple callable",
                "supported",
                "unsupported",
                "supported",
                "partial",
                "unsupported",
                "partial",
            ),
            (
                "java",
                "array wildcard no_result",
                "named union intersection",
                "unsupported",
                "unsupported",
                "unsupported",
                "unsupported",
                "supported",
                "partial",
            ),
            (
                "php",
                "union intersection nullable no_result",
                "named",
                "unsupported",
                "unsupported",
                "unsupported",
                "unsupported",
                "unsupported",
                "unsupported",
            ),
            (
                "ruby",
                "",
                "named",
                "unsupported",
                "unsupported",
                "unsupported",
                "unsupported",
                "unsupported",
                "unsupported",
            ),
        ),
    )
    def test_empty_and_populated_maps_advertise_the_same_complete_profile(
        self,
        examples: ExampleMaps,
        language: str,
        supported: str,
        partial: str,
        ordered: str,
        unspecified: str,
        fixed: str,
        repeated: str,
        bounds: str,
        arguments: str,
    ) -> None:
        populated = examples.scan(language)
        empty = examples.application.generate_map(
            language, str(examples.root(language)), ScanPolicy(excluded_patterns=("**",))
        )
        assert not empty.extraction.files
        assert empty.producer == populated.producer
        profile = populated.producer.extractor
        forms = set(SourceTypeKind) - {SourceTypeKind.ABSENT, SourceTypeKind.UNSUPPORTED}
        assert profile.type_forms.keys() == forms
        assert {
            kind.value for kind, status in profile.type_forms.items() if status is CapabilityStatus.SUPPORTED
        } == set(supported.split())
        assert {kind.value for kind, status in profile.type_forms.items() if status is CapabilityStatus.PARTIAL} == set(
            partial.split()
        )
        assert profile.callable_parameter_modes == {"ordered": ordered, "unspecified": unspecified}
        assert profile.tuple_element_modes == {"fixed": fixed, "repeated": repeated}
        assert profile.wildcard_bounds == {"upper": bounds, "lower": bounds, "unbounded": bounds}
        assert profile.named_type_arguments == arguments
        assert profile.named_type_resolution is CapabilityStatus.PARTIAL
        coverage = next(
            item for item in populated.producer.capabilities if item.capability is FactCapability.TYPE_REFERENCES
        )
        assert coverage.status is CapabilityStatus.PARTIAL
