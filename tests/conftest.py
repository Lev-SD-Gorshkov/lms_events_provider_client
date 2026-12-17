from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock

import pytest


@pytest.fixture
def no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    """Отключает реальные паузы в retry-логике."""
    monkeypatch.setattr(asyncio, 'sleep', AsyncMock())
