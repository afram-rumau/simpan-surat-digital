import pytest
from django.core.cache import cache


@pytest.fixture(autouse=True)
def _bersihkan_cache():
    cache.clear()
    yield
    cache.clear()
