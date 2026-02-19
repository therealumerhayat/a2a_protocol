# conftest.py — global pytest configuration for the a2a test suite

import pytest

# Configure pytest-asyncio to use "auto" mode so every async test
# function is automatically wrapped in an event loop without needing
# the @pytest.mark.asyncio decorator on each one individually.
# (Requires pytest-asyncio >= 0.21)

def pytest_configure(config):
    config.addinivalue_line(
        "markers",
        "asyncio: mark test as async (handled by pytest-asyncio)",
    )
