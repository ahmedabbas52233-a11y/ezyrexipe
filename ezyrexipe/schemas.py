"""Response models. These are the contract between backend and frontend."""

from __future__ import annotations

from pydantic import BaseModel


class Ingredient(BaseModel):
    name: str
    measure: str = ""
    aisle: str = "Other"


class Step(BaseModel):
    text: str
    minutes: int | None = None  # first duration mentioned in the step, if any


class Diet(BaseModel):
    """Best-effort flags derived from ingredient names; not a dietary guarantee."""

    vegetarian: bool = False
    vegan: bool = False


class RecipeSummary(BaseModel):
    id: str
    name: str
    image: str | None = None


class Recipe(RecipeSummary):
    area: str | None = None
    category: str | None = None
    tags: list[str] = []
    youtube: str | None = None
    source: str | None = None
    ingredients: list[Ingredient] = []
    steps: list[Step] = []
    diet: Diet = Diet()


class Area(BaseModel):
    name: str
    label: str
    flag: str
    country: str
