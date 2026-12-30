from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from ezyrexipe.config import Settings
from ezyrexipe.main import create_app

from . import fake_mealdb


class Upstream:
    """Fake TheMealDB transport that records calls and can be told to fail."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.failing = False
        self.override: Callable[[httpx.Request], httpx.Response] | None = None

    def __call__(self, request: httpx.Request) -> httpx.Response:
        endpoint = request.url.path.rsplit("/", 1)[-1]
        self.calls.append(endpoint)
        if self.override:
            return self.override(request)
        if self.failing:
            return httpx.Response(503, json={"error": "down"})
        return httpx.Response(200, json=fake_mealdb.respond(endpoint, dict(request.url.params)))


@pytest.fixture
def upstream() -> Upstream:
    return Upstream()


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(base_url="https://mealdb.test/api", retry_delay=0, frontend_dir=tmp_path / "missing")


@pytest.fixture
def client(upstream: Upstream, settings: Settings) -> Iterator[TestClient]:
    app = create_app(settings, transport=httpx.MockTransport(upstream))
    with TestClient(app) as c:
        yield c
