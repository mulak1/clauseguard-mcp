"""Shared pytest fixtures ensuring zero host /tmp SQLite mutation across all test modules."""

from __future__ import annotations

from pathlib import Path

import pytest

from clauseguard_mcp import analytics, oauth
from clauseguard_mcp.persistence import configure_db_for_tests


@pytest.fixture(autouse=True)
def _isolate_clauseguard_sqlite(tmp_path: Path):
    configure_db_for_tests(tmp_path / "clauseguard_pytest.sqlite3")
    analytics._RECENT_EVENTS.clear()
    oauth._FREE_USAGE_COUNTS.clear()
    yield
    configure_db_for_tests(None)
