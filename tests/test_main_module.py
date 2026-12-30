from __future__ import annotations

import threading
import time

import pytest

from ezyrexipe.__main__ import _wait_until_started


class FakeServer:
    def __init__(self, start_after: float | None) -> None:
        self.started = False
        self._start_after = start_after

    def run(self) -> None:
        if self._start_after is None:
            return  # dies immediately, like uvicorn when the port is taken
        time.sleep(self._start_after)
        self.started = True
        time.sleep(0.3)


def launch(start_after: float | None) -> tuple[FakeServer, threading.Thread]:
    server = FakeServer(start_after)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    return server, thread


def test_waits_for_a_server_that_starts():
    server, thread = launch(0.1)
    _wait_until_started(server, thread, timeout=2)  # type: ignore[arg-type]
    assert server.started


def test_fails_fast_when_the_server_dies_instead_of_hanging():
    server, thread = launch(None)
    with pytest.raises(RuntimeError, match="port"):
        _wait_until_started(server, thread, timeout=2)  # type: ignore[arg-type]


def test_gives_up_after_the_timeout():
    server, thread = launch(5)
    with pytest.raises(RuntimeError, match="in time"):
        _wait_until_started(server, thread, timeout=0.2)  # type: ignore[arg-type]
