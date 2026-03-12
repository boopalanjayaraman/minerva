import asyncio
import pytest


@pytest.fixture(scope="module")
def event_loop():
    """Single event loop shared across the whole test module."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()
