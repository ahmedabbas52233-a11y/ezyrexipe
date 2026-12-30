"""Runtime configuration, overridable with environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    base_url: str = field(
        default_factory=lambda: os.environ.get("MEALDB_BASE_URL", "https://www.themealdb.com/api/json/v1/1")
    )
    timeout: float = field(default_factory=lambda: _env_float("MEALDB_TIMEOUT", 10.0))
    retries: int = 2
    retry_delay: float = 0.25
    max_concurrency: int = 8

    # Cache lifetimes in seconds.
    static_ttl: float = 24 * 3600
    list_ttl: float = 3600
    recipe_ttl: float = 6 * 3600
    featured_ttl: float = 600

    frontend_dir: Path | None = field(
        default_factory=lambda: Path(
            os.environ.get("EZYREXIPE_FRONTEND", Path(__file__).resolve().parent.parent / "frontend")
        )
    )
