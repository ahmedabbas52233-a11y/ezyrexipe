from __future__ import annotations

import asyncio

import pytest

from ezyrexipe.cache import TTLCache


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


def test_entries_expire():
    clock = Clock()
    cache: TTLCache[int] = TTLCache(ttl=10, clock=clock)
    cache.set("a", 1)
    assert cache.peek("a") == 1
    clock.now = 10.1
    assert cache.peek("a") is None
    assert len(cache) == 0


def test_evicts_when_full():
    cache: TTLCache[int] = TTLCache(ttl=10, maxsize=2)
    for i in range(5):
        cache.set(str(i), i)
    assert len(cache) == 2


def test_single_flight_runs_loader_once():
    cache: TTLCache[str] = TTLCache(ttl=60)
    calls = 0

    async def loader() -> str:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.01)
        return "value"

    async def run() -> list[str]:
        return await asyncio.gather(*(cache.get_or_load("k", loader) for _ in range(10)))

    assert asyncio.run(run()) == ["value"] * 10
    assert calls == 1


def test_failures_are_not_cached_and_reach_every_waiter():
    cache: TTLCache[str] = TTLCache(ttl=60)
    calls = 0

    async def broken() -> str:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.01)
        raise RuntimeError("boom")

    async def run() -> None:
        results = await asyncio.gather(
            *(cache.get_or_load("k", broken) for _ in range(3)), return_exceptions=True
        )
        assert all(isinstance(r, RuntimeError) for r in results)

    asyncio.run(run())
    assert calls == 1

    async def fixed() -> str:
        return "ok"

    assert asyncio.run(cache.get_or_load("k", fixed)) == "ok"


@pytest.mark.parametrize("value", [0, "", [], False])
def test_falsy_values_are_cached_by_peek_semantics(value):
    """Documented limitation: peek() treats None as a miss, falsy values are fine."""
    cache: TTLCache = TTLCache(ttl=60)
    cache.set("k", value)
    assert cache.peek("k") == value


def test_cancelling_one_caller_does_not_fail_the_others():
    """A client that disconnects mid-load must not take everyone else's request down with it."""
    cache: TTLCache[str] = TTLCache(ttl=60)
    calls = 0

    async def slow() -> str:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.05)
        return "value"

    async def run() -> str:
        first = asyncio.create_task(cache.get_or_load("k", slow))
        await asyncio.sleep(0.01)
        second = asyncio.create_task(cache.get_or_load("k", slow))
        await asyncio.sleep(0.01)
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        return await second

    assert asyncio.run(run()) == "value"
    assert calls == 1
