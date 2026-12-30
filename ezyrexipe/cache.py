"""A tiny async TTL cache with single-flight loading.

If 12 requests ask for the same key while it is being fetched, only one upstream
call is made and the rest await its result.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from typing import Any, Generic, TypeVar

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

        pending = self._inflight.get(key)
        if pending is not None:
            return await pending

        future: asyncio.Future[Any] = asyncio.get_running_loop().create_future()
        self._inflight[key] = future
        try:
            value = await loader()
        except BaseException as exc:
            future.set_exception(exc)
            future.exception()  # mark retrieved so asyncio does not warn when nobody awaits
            raise
        else:
            self.set(key, value)
            future.set_result(value)
            return value
        finally:
            self._inflight.pop(key, None)
