from modwire.application import CacheOptions

from ..support.service_test import ServiceTestCase


class ApplicationTestCase(ServiceTestCase):
    def cache_options(self, namespace: str) -> CacheOptions:
        return CacheOptions(directory=str(self.workspace / "cache"), namespace=namespace, max_bytes=10_000_000)
