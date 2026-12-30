"""FastAPI application: JSON API under /api, static PWA at /."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from urllib.parse import urlparse

import httpx
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import __version__
from .cache import TTLCache
from .config import Settings
from .mealdb import MealDB, UpstreamError
from .schemas import Area, Recipe, RecipeSummary

log = logging.getLogger("ezyrexipe")

# Short, harmless values only: letters, spaces, hyphens, apostrophes.
_LABEL = re.compile(r"^[\w '\-]{1,40}$", re.UNICODE)
_ID = re.compile(r"^\d{1,10}$")

CSP = (
    "default-src 'self'; img-src 'self' data: https:; style-src 'self'; script-src 'self'; "
    "connect-src 'self'; font-src 'self'; manifest-src 'self'; worker-src 'self'; "
    "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)


# The interactive docs page loads Swagger UI from a CDN and runs an inline script, so it needs a looser policy
# than the app itself. It only applies to /api/docs.
DOCS_CSP = (
    "default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "img-src 'self' data: https://fastapi.tiangolo.com; connect-src 'self'; frame-ancestors 'none'"
)

MAX_IMAGE_BYTES = 4_000_000
MAX_REDIRECTS = 3
IMAGE_CACHE = "public, max-age=604800, immutable"


def _label(value: str) -> str:
    if not _LABEL.match(value):
        raise HTTPException(422, "Invalid value")
    return value


def create_app(
    settings: Settings | None = None, transport: httpx.AsyncBaseTransport | None = None
) -> FastAPI:
    """Build the app. ``transport`` lets tests replace the network with a fake."""
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with httpx.AsyncClient(
            timeout=settings.timeout,
            transport=transport,
            headers={"User-Agent": f"ezyrexipe/{__version__}"},
        ) as http:
            app.state.db = MealDB(http, settings)
            warm = None
            if transport is None:  # real deployment: fill the caches so the first visitor isn't waiting

                async def warm_up() -> None:
                    with contextlib.suppress(Exception):
                        # The home page is the dish catalogue, so that is what the first visitor needs ready.
                        await asyncio.gather(app.state.db.areas(), app.state.db.catalog())

                warm = asyncio.create_task(warm_up())
            yield
            if warm:
                warm.cancel()

    app = FastAPI(
        title="Ezyrexipe API",
        version=__version__,
        lifespan=lifespan,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        redoc_url=None,
    )

    photos: TTLCache[tuple[bytes, str]] = TTLCache(ttl=86400, maxsize=400)
    image_hosts = {"www.themealdb.com", "themealdb.com", urlparse(settings.base_url).hostname or ""}

    def db(request: Request) -> MealDB:
        return request.app.state.db  # type: ignore[no-any-return]

    @app.exception_handler(UpstreamError)
    async def upstream_failed(_: Request, exc: UpstreamError) -> JSONResponse:
        return JSONResponse({"detail": "The recipe service is unavailable. Try again shortly."}, 502)

    @app.middleware("http")
    async def headers(request: Request, call_next):  # type: ignore[no-untyped-def]
        response = await call_next(request)
        path = request.url.path
        response.headers["Content-Security-Policy"] = DOCS_CSP if path.startswith("/api/docs") else CSP
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if (
            request.method == "GET"
            and response.status_code == 200
            and path.startswith("/api/")
            and path not in {"/api/random", "/api/health", "/api/image"}
            and not path.startswith("/api/docs")
            and not path.startswith("/api/openapi")
        ):
            response.headers.setdefault("Cache-Control", "public, max-age=300")
        return response

    # ------------------------------------------------------------------ #

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/api/image")
    async def image(
        request: Request,
        u: Annotated[str, Query(max_length=400)],
        size: Literal["small", "medium", "large", "original"] = "medium",
    ) -> Response:
        """Fetch a dish photo on the browser's behalf.

        Serving photos from our own origin avoids hotlink, referrer and mixed-content problems and lets
        the browser and service worker cache them. Only TheMealDB hosts are allowed (no open proxy).
        """
        parsed = urlparse(u)
        if parsed.scheme not in {"http", "https"} or parsed.hostname not in image_hosts:
            raise HTTPException(422, "Unsupported image address")
        http: httpx.AsyncClient = request.app.state.db._http

        async def get(url: str) -> httpx.Response | None:
            """GET with redirects followed by hand, so every hop is checked against the host allow-list."""
            for _ in range(MAX_REDIRECTS + 1):
                upstream = await http.get(url, follow_redirects=False)
                location = upstream.headers.get("location")
                if not (upstream.is_redirect and location):
                    return upstream
                url = str(httpx.URL(url).join(location))
                hop = urlparse(url)
                if hop.scheme not in {"http", "https"} or hop.hostname not in image_hosts:
                    return None
            return None

        async def fetch() -> tuple[bytes, str]:
            # TheMealDB serves resized copies at <image>/small|medium|large; fall back to the original file.
            candidates = [u] if size == "original" else [f"{u.rstrip('/')}/{size}", u]
            for candidate in candidates:
                try:
                    upstream = await get(candidate)
                except httpx.HTTPError:
                    continue
                if upstream is None:
                    continue
                kind = upstream.headers.get("content-type", "").split(";")[0].strip().lower()
                ok = upstream.status_code == 200 and kind.startswith("image/")
                if ok and len(upstream.content) <= MAX_IMAGE_BYTES:
                    return upstream.content, kind
            raise LookupError(u)

        try:
            body, kind = await photos.get_or_load(f"{size}|{u}", fetch)
        except LookupError:
            body = None
        if body is not None:
            return Response(body, media_type=kind, headers={"Cache-Control": IMAGE_CACHE})
        raise HTTPException(404, "Image not available")

    @app.get("/api/areas")
    async def areas(request: Request) -> list[Area]:
        return await db(request).areas()

    @app.get("/api/categories")
    async def categories(request: Request) -> list[str]:
        return await db(request).categories()

    @app.get("/api/dishes")
    async def dishes(
        request: Request,
        offset: Annotated[int, Query(ge=0, le=5000)] = 0,
        limit: Annotated[int, Query(ge=1, le=60)] = 24,
    ) -> dict[str, object]:
        """A page of the whole catalogue, varied from one dish to the next."""
        everything = await db(request).catalog()
        return {"total": len(everything), "items": everything[offset : offset + limit]}

    @app.get("/api/featured")
    async def featured(request: Request) -> list[Recipe]:
        return await db(request).featured()

    @app.get("/api/random")
    async def random_recipe(request: Request) -> Recipe:
        return await db(request).random()

    @app.get("/api/recipes")
    async def list_recipes(
        request: Request,
        area: str | None = None,
        category: str | None = None,
        ingredient: str | None = None,
    ) -> list[RecipeSummary]:
        """Browse by exactly one of: area, category or main ingredient."""
        given = [(k, v) for k, v in (("area", area), ("category", category), ("ingredient", ingredient)) if v]
        if len(given) != 1:
            raise HTTPException(422, "Provide exactly one of: area, category, ingredient")
        kind, value = given[0]
        value = _label(value)
        store = db(request)
        if kind == "area":
            return await store.by_area(value)
        if kind == "category":
            return await store.by_category(value)
        return await store.by_ingredient(value.replace(" ", "_"))

    @app.get("/api/search")
    async def search(request: Request, q: Annotated[str, Query(min_length=2, max_length=60)]) -> list[Recipe]:
        return await db(request).search(q.strip())

    @app.get("/api/recipes/batch")
    async def batch(request: Request, ids: Annotated[str, Query(max_length=600)]) -> list[Recipe]:
        """Resolve saved ids (favorites, meal plan) to full recipes."""
        wanted = [i for i in ids.split(",") if i]
        if not wanted or len(wanted) > 50 or not all(_ID.match(i) for i in wanted):
            raise HTTPException(422, "ids must be 1-50 comma-separated numeric ids")
        return await db(request).recipes(wanted)

    @app.get("/api/recipes/{recipe_id}")
    async def one_recipe(request: Request, recipe_id: str) -> Recipe:
        if not _ID.match(recipe_id):
            raise HTTPException(422, "Invalid recipe id")
        recipe = await db(request).recipe(recipe_id)
        if recipe is None:
            raise HTTPException(404, "Recipe not found")
        return recipe

    # ------------------------------------------------------------------ #

    if settings.frontend_dir and settings.frontend_dir.is_dir():
        app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")
    else:
        log.warning("Frontend directory not found; serving the API only")

    return app


app = create_app()
