"""Browser tests: boot the fake TheMealDB and the real app as subprocesses, then drive Chromium."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest

pytest.importorskip("playwright")
from playwright.sync_api import Browser, Page, sync_playwright  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait(url: str, proc: subprocess.Popen[bytes]) -> None:
    for _ in range(100):
        if proc.poll() is not None:
            raise RuntimeError(f"process for {url} exited early")
        try:
            urllib.request.urlopen(url, timeout=0.5).read()
            return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError(f"timed out waiting for {url}")


@pytest.fixture(scope="session")
def base_url() -> Iterator[str]:
    mock_port, app_port = _free_port(), _free_port()
    mock = subprocess.Popen(
        [sys.executable, str(ROOT / "scripts" / "mock_mealdb.py")],
        cwd=ROOT,
        env={**os.environ, "MOCK_PORT": str(mock_port)},
    )
    app = subprocess.Popen(
        [sys.executable, "-m", "ezyrexipe", "--port", str(app_port)],
        cwd=ROOT,
        env={**os.environ, "MEALDB_BASE_URL": f"http://127.0.0.1:{mock_port}"},
    )
    try:
        _wait(f"http://127.0.0.1:{mock_port}/list.php?a=list", mock)
        _wait(f"http://127.0.0.1:{app_port}/api/health", app)
        yield f"http://127.0.0.1:{app_port}"
    finally:
        for proc in (app, mock):
            proc.terminate()
            proc.wait(timeout=10)


@pytest.fixture(scope="session")
def browser() -> Iterator[Browser]:
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def page(browser: Browser, base_url: str) -> Iterator[Page]:
    """A fresh browser context per test (clean localStorage) that fails on console errors."""
    context = browser.new_context(viewport={"width": 1360, "height": 860}, service_workers="block")
    page = context.new_page()
    problems: list[str] = []
    page.on(
        "console",
        lambda m: problems.append(m.text) if m.type == "error" and "status of 502" not in m.text else None,
    )  # 502s are injected on purpose
    page.on("pageerror", lambda e: problems.append(str(e)))
    page.problems = problems  # tests that break things on purpose can clear this
    page.goto(base_url)
    page.wait_for_selector(".card")
    yield page
    context.close()
    assert not problems, f"browser reported problems: {problems}"
