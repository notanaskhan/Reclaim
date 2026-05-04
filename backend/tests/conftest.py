"""Pytest configuration for backend tests."""

import pytest


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "integration: requires RUN_INTEGRATION=1 and a reachable Postgres",
    )
