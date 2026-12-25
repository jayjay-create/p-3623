"""Short waits, so that a failing browser test fails in seconds."""

import pytest
from playwright.sync_api import expect

WAIT_MILLISECONDS = 5_000

expect.set_options(timeout=WAIT_MILLISECONDS)


@pytest.fixture
def context(context):
    context.set_default_timeout(WAIT_MILLISECONDS)
    context.set_default_navigation_timeout(WAIT_MILLISECONDS)
    return context
