"""Async client for TheMealDB with caching, retries and bounded concurrency."""

from __future__ import annotations

import asyncio
import logging
import random
from typing import Any

import httpx

from .cache import TTLCache
from .config import Settings
from .enrich import COUNTRIES, FLAGS, LABEL_FIXES, recipe_from, summary_from
from .schemas import Area, Recipe, RecipeSummary

log = logging.getLogger("ezyrexipe.mealdb")


class UpstreamError(Exception):
    """TheMealDB could not be reached or returned something unusable."""


class MealDB:
    def __init__(self, http: httpx.AsyncClient, settings: Settings) -> None:
        self._http = http
        self._settings = settings
        self._sem = asyncio.Semaphore(settings.max_concurrency)

        self._static: TTLCache[Any] = TTLCache(settings.static_ttl)
        self._lists: TTLCache[list[RecipeSummary]] = TTLCache(settings.list_ttl)
        self._searches: TTLCache[list[Recipe]] = TTLCache(settings.list_ttl)
        self._recipes: TTLCache[Recipe] = TTLCache(settings.recipe_ttl, maxsize=4096)
        self._featured: TTLCache[list[Recipe]] = TTLCache(settings.featured_ttl, maxsize=4)

    # ------------------------------------------------------------------ #
    # transport
    # ------------------------------------------------------------------ #

    async def _get(self, endpoint: str, **params: str) -> dict[str, Any]:
        url = f"{self._settings.base_url.rstrip('/')}/{endpoint}"
        last: Exception | None = None
        for attempt in range(self._settings.retries + 1):
            try:
                async with self._sem:
                    response = await self._http.get(url, params=params)
                if response.status_code >= 500:
                    raise httpx.HTTPStatusError("server error", request=response.request, response=response)
                response.raise_for_status()
                data = response.json()
                if not isinstance(data, dict):
                    raise ValueError("unexpected payload")
                return data
            except (httpx.HTTPError, ValueError) as exc:
                last = exc
                log.warning("TheMealDB %s failed (attempt %d): %s", endpoint, attempt + 1, exc)
                if attempt < self._settings.retries:
                    await asyncio.sleep(self._settings.retry_delay * (attempt + 1))
        raise UpstreamError(f"TheMealDB request failed: {endpoint}") from last

    @staticmethod
    def _meals(payload: dict[str, Any]) -> list[dict[str, Any]]:
        meals = payload.get("meals")
        # TheMealDB answers "no results" with null (sometimes the string "None Found").
        return meals if isinstance(meals, list) else []

    # ------------------------------------------------------------------ #
    # catalogue
    # ------------------------------------------------------------------ #

    async def areas(self) -> list[Area]:
        async def load() -> list[Area]:
            names = sorted(m["strArea"] for m in self._meals(await self._get("list.php", a="list")))
            return [
                Area(
                    name=n,
                    label=LABEL_FIXES.get(n, n),
                    flag=FLAGS.get(n, "🍽️"),
                    country=COUNTRIES.get(n, ""),
                )
                for n in names
            ]

        return await self._static.get_or_load("areas", load)

    async def categories(self) -> list[str]:
        async def load() -> list[str]:
            return sorted(m["strCategory"] for m in self._meals(await self._get("list.php", c="list")))

        return await self._static.get_or_load("categories", load)

    async def _filter(self, kind: str, value: str) -> list[RecipeSummary]:
        async def load() -> list[RecipeSummary]:
            return [summary_from(m) for m in self._meals(await self._get("filter.php", **{kind: value}))]

        return await self._lists.get_or_load(f"filter:{kind}:{value.lower()}", load)

    async def by_area(self, area: str) -> list[RecipeSummary]:
        return await self._filter("a", area)

    async def by_category(self, category: str) -> list[RecipeSummary]:
        return await self._filter("c", category)

    async def by_ingredient(self, ingredient: str) -> list[RecipeSummary]:
        return await self._filter("i", ingredient)

    # ------------------------------------------------------------------ #
    # recipes
    # ------------------------------------------------------------------ #

    async def search(self, query: str) -> list[Recipe]:
        async def load() -> list[Recipe]:
            recipes = [recipe_from(m) for m in self._meals(await self._get("search.php", s=query))]
            for r in recipes:
                self._recipes.set(r.id, r)
            return recipes

        return await self._searches.get_or_load(f"search:{query.lower()}", load)

    async def recipe(self, recipe_id: str) -> Recipe | None:
        async def load() -> Recipe:
            meals = self._meals(await self._get("lookup.php", i=recipe_id))
            if not meals:
                raise LookupError(recipe_id)
            return recipe_from(meals[0])

        try:
            return await self._recipes.get_or_load(recipe_id, load)
        except LookupError:
            return None

    async def recipes(self, ids: list[str]) -> list[Recipe]:
        """Fetch many recipes concurrently, preserving order and skipping unknown ids."""
        found = await asyncio.gather(*(self.recipe(i) for i in dict.fromkeys(ids)))
        return [r for r in found if r is not None]

    async def random(self) -> Recipe:
        meals = self._meals(await self._get("random.php"))
        if not meals:
            raise UpstreamError("TheMealDB returned no random recipe")
        recipe = recipe_from(meals[0])
        self._recipes.set(recipe.id, recipe)
        return recipe

    async def catalog(self) -> list[RecipeSummary]:
        """Every dish we can list, interleaved across categories so neighbours differ. Cached for an hour."""

        async def load() -> list[RecipeSummary]:
            lists = await asyncio.gather(
                *(self.by_category(c) for c in await self.categories()), return_exceptions=True
            )
            pools = [random.sample(found, len(found)) for found in lists if isinstance(found, list) and found]
            if not pools:
                raise UpstreamError("TheMealDB returned no dishes")
            random.shuffle(pools)
            seen: set[str] = set()
            dishes: list[RecipeSummary] = []
            for row in range(max(len(pool) for pool in pools)):
                for pool in pools:
                    if row < len(pool) and pool[row].id not in seen:
                        seen.add(pool[row].id)
                        dishes.append(pool[row])
            return dishes

        return await self._lists.get_or_load("catalog", load)

    async def featured(self, count: int = 12) -> list[Recipe]:
        """A cached home-page shelf. One call here replaces dozens of browser requests."""

        async def load() -> list[Recipe]:
            batch = await asyncio.gather(*(self.random() for _ in range(count + 8)), return_exceptions=True)
            unique = {r.id: r for r in batch if isinstance(r, Recipe)}
            if not unique:
                raise UpstreamError("TheMealDB returned no featured recipes")
            # Show variety: one dish per cuisine first, then fill any remaining places.
            picked: list[Recipe] = []
            seen_areas: set[str] = set()
            for recipe in unique.values():
                if recipe.area not in seen_areas:
                    seen_areas.add(recipe.area)
                    picked.append(recipe)
            rest = [r for r in unique.values() if r not in picked]
            return (picked + rest)[:count]

        return await self._featured.get_or_load(f"featured:{count}", load)
