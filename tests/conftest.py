"""Outils communs aux tests."""

from __future__ import annotations

import pytest

from robohive.core.config import load_config
from robohive.core.engine import WarehouseEngine


@pytest.fixture
def make_engine():
    """Fabrique de simulations : `make_engine("scenario", {surcharges})`."""
    engines = []

    def build(scenario: str = "journee_type", overrides: dict | None = None) -> WarehouseEngine:
        engine = WarehouseEngine(load_config(scenario, overrides or {}))
        engines.append(engine)
        return engine

    yield build
    for engine in engines:
        engine.bus.close()
