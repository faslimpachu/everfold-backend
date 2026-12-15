import os
import shutil
import tempfile

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("DATABASE_URL", "")
os.environ.setdefault("PAYMENT_PROVIDER", "mock")
os.environ.setdefault("OTP_TEST_MODE", "true")

_tmp = tempfile.mkdtemp(prefix="calendar-test-")
os.environ.setdefault("PRIVATE_STORAGE_LOCAL_ROOT", os.path.join(_tmp, "private"))
os.environ.setdefault("PUBLIC_MEDIA_ROOT", os.path.join(_tmp, "public"))

import pytest  # noqa: E402


def pytest_sessionfinish(session, exitstatus):
    shutil.rmtree(_tmp, ignore_errors=True)


@pytest.fixture(autouse=True)
def _clear_cache():
    from django.core.cache import cache

    cache.clear()
    yield


@pytest.fixture(autouse=True)
def _no_delayed_revalidation(settings):
    """The follow-up storefront revalidation timer would fire into later tests; tests opt in explicitly."""
    settings.STOREFRONT_REVALIDATE_SETTLE_SECONDS = 0
