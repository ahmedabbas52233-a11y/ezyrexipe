"""A tiny async TTL cache with single-flight loading.

If 12 requests ask for the same key while it is being fetched, only one upstream
call is made and the rest await its result.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Generic, TypeVar

T = TypeVar("T")


class TTLCache(Generic[T]):
    def __init__(
        self,
        ttl: float,
        maxsize: int = 2048,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._ttl = ttl
        self._maxsize = maxsize
        self._clock = clock
        self._data: dict[str, tuple[float, T]] = {}
        self._inflight: dict[str, asyncio.Future[T]] = {}

    def __len__(self) -> int:
        return len(self._data)

    def peek(self, key: str) -> T | None:
        entry = self._data.get(key)
        if entry is None:
            return None
        expires, value = entry
        if expires <= self._clock():
            del self._data[key]
            return None
        return value

    def set(self, key: str, value: T) -> None:
        if len(self._data) >= self._maxsize:
            # Evict the entry closest to expiry; good enough for this workload.
            oldest = min(self._data, key=lambda k: self._data[k][0])
            del self._data[oldest]
        self._data[key] = (self._clock() + self._ttl, value)

    async def get_or_load(self, key: str, loader: Callable[[], Awaitable[T]]) -> T:
        hit = self.peek(key)
        if hit is not None:
            return hit

        task = self._inflight.get(key)
        if task is None:
            task = asyncio.ensure_future(self._load(key, loader))
            # If every caller gives up (client disconnects), nobody awaits the task: mark any error as seen.
            task.add_done_callback(lambda t: t.cancelled() or t.exception())
            self._inflight[key] = task
        # shield: cancelling one waiting request must not cancel the shared load for everyone else.
        return await asyncio.shield(task)

    async def _load(self, key: str, loader: Callable[[], Awaitable[T]]) -> T:
        try:
            value = await loader()
            self.set(key, value)
            return value
        finally:
            self._inflight.pop(key, None)
