"""Turn raw TheMealDB payloads into clean, typed recipes.

TheMealDB ships ``strIngredient1..20`` / ``strMeasure1..20`` columns and one big
instruction blob. Everything here is deterministic and side-effect free so it is
easy to unit test. Nothing is invented: if the source has no data for a field
(ratings, calories, cooking time) it is simply absent.
"""

from __future__ import annotations

import re
from typing import Any

from .schemas import Diet, Ingredient, Recipe, RecipeSummary, Step

# --------------------------------------------------------------------------- #
# Ingredient classification (best effort, keyword based)
# --------------------------------------------------------------------------- #


def _words(*items: str) -> re.Pattern[str]:
    """Whole-word matcher with optional plural, so 'ham' never matches 'graham'."""
    return re.compile(r"\b(?:" + "|".join(re.escape(i) for i in items) + r")(?:e?s)?\b", re.I)


MEAT = _words(
    "chicken",
    "beef",
    "pork",
    "lamb",
    "mutton",
    "bacon",
    "ham",
    "sausage",
    "steak",
    "mince",
    "turkey",
    "duck",
    "veal",
    "goat",
    "prosciutto",
    "pancetta",
    "chorizo",
    "salami",
    "lard",
    "gelatine",
    "gelatin",
    "oxtail",
    "venison",
    "rabbit",
    "liver",
    "kidney",
    "brisket",
    "ribs",
    "meatball",
    "pepperoni",
    "suet",
)
FISH = _words(
    "fish",
    "salmon",
    "tuna",
    "cod",
    "prawn",
    "shrimp",
    "anchovy",
    "anchovie",
    "mackerel",
    "squid",
    "crab",
    "lobster",
    "mussel",
    "clam",
    "oyster",
    "scallop",
    "haddock",
    "sardine",
    "trout",
    "herring",
    "kipper",
    "monkfish",
    "seabass",
    "snapper",
    "octopus",
    "calamari",
)
ANIMAL_PRODUCT = _words(
    "milk",
    "cheese",
    "butter",
    "cream",
    "egg",
    "yogurt",
    "yoghurt",
    "honey",
    "ghee",
    "mayonnaise",
    "custard",
    "parmesan",
    "mozzarella",
    "cheddar",
    "feta",
    "ricotta",
    "mascarpone",
    "buttermilk",
    "paneer",
)

AISLES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Meat & Seafood", re.compile(MEAT.pattern + "|" + FISH.pattern, re.I)),
    ("Dairy & Eggs", ANIMAL_PRODUCT),
    (
        "Produce",
        _words(
            "onion",
            "garlic",
            "tomato",
            "lettuce",
            "potato",
            "carrot",
            "pepper",
            "lemon",
            "lime",
            "apple",
            "banana",
            "berry",
            "ginger",
            "chilli",
            "chili",
            "mushroom",
            "spinach",
            "broccoli",
            "cucumber",
            "avocado",
            "celery",
            "leek",
            "shallot",
            "courgette",
            "zucchini",
            "aubergine",
            "eggplant",
            "squash",
            "pumpkin",
            "cabbage",
            "cauliflower",
            "parsley",
            "coriander",
            "cilantro",
            "basil",
            "mint",
            "thyme",
            "rosemary",
            "dill",
            "chive",
            "spring onion",
            "scallion",
            "orange",
            "mango",
            "pineapple",
            "grape",
            "pear",
            "peach",
            "plum",
            "cherry",
            "beetroot",
            "radish",
            "kale",
            "asparagus",
            "okra",
            "sage",
            "bay leaf",
            "pea",
            "bean",
            "sweetcorn",
        ),
    ),
    (
        "Spices",
        _words(
            "salt",
            "cumin",
            "turmeric",
            "paprika",
            "cinnamon",
            "nutmeg",
            "clove",
            "cardamom",
            "saffron",
            "oregano",
            "cayenne",
            "curry powder",
            "garam masala",
            "allspice",
            "star anise",
            "fennel seed",
            "mustard seed",
            "peppercorn",
            "chilli powder",
            "chili powder",
            "coriander seed",
            "vanilla",
            "baking powder",
            "bicarbonate",
        ),
    ),
    (
        "Pantry",
        _words(
            "rice",
            "pasta",
            "bread",
            "flour",
            "noodle",
            "spaghetti",
            "couscous",
            "quinoa",
            "oat",
            "sugar",
            "oil",
            "vinegar",
            "stock",
            "broth",
            "sauce",
            "paste",
            "lentil",
            "chickpea",
            "tin",
            "can",
            "coconut milk",
            "soy",
            "tortilla",
            "breadcrumb",
            "panko",
            "cornflour",
            "cornstarch",
            "syrup",
            "chocolate",
            "cocoa",
            "yeast",
            "tahini",
            "olive",
            "nut",
            "almond",
            "walnut",
            "cashew",
            "peanut",
            "raisin",
        ),
    ),
)

# Flags keyed by TheMealDB area name; used for the cuisine browser.
FLAGS: dict[str, str] = {
    "American": "🇺🇸",
    "British": "🇬🇧",
    "Canadian": "🇨🇦",
    "Chinese": "🇨🇳",
    "Croatian": "🇭🇷",
    "Dutch": "🇳🇱",
    "Egyptian": "🇪🇬",
    "Filipino": "🇵🇭",
    "French": "🇫🇷",
    "Greek": "🇬🇷",
    "Indian": "🇮🇳",
    "Irish": "🇮🇪",
    "Italian": "🇮🇹",
    "Jamaican": "🇯🇲",
    "Japanese": "🇯🇵",
    "Kenyan": "🇰🇪",
    "Malaysian": "🇲🇾",
    "Mexican": "🇲🇽",
    "Moroccan": "🇲🇦",
    "Polish": "🇵🇱",
    "Portuguese": "🇵🇹",
    "Russian": "🇷🇺",
    "Spanish": "🇪🇸",
    "Thai": "🇹🇭",
    "Tunisian": "🇹🇳",
    "Turkish": "🇹🇷",
    "Ukrainian": "🇺🇦",
    "Uruguayan": "🇺🇾",
    "Vietnamese": "🇻🇳",
    "Venezulan": "🇻🇪",
    "Unknown": "🌍",
}


# TheMealDB names cuisines by nationality; the app also shows the country itself.
COUNTRIES: dict[str, str] = {
    "American": "United States",
    "British": "United Kingdom",
    "Canadian": "Canada",
    "Chinese": "China",
    "Croatian": "Croatia",
    "Dutch": "Netherlands",
    "Egyptian": "Egypt",
    "Filipino": "Philippines",
    "French": "France",
    "Greek": "Greece",
    "Indian": "India",
    "Irish": "Ireland",
    "Italian": "Italy",
    "Jamaican": "Jamaica",
    "Japanese": "Japan",
    "Kenyan": "Kenya",
    "Malaysian": "Malaysia",
    "Mexican": "Mexico",
    "Moroccan": "Morocco",
    "Polish": "Poland",
    "Portuguese": "Portugal",
    "Russian": "Russia",
    "Spanish": "Spain",
    "Thai": "Thailand",
    "Tunisian": "Tunisia",
    "Turkish": "Turkey",
    "Ukrainian": "Ukraine",
    "Uruguayan": "Uruguay",
    "Vietnamese": "Vietnam",
    "Venezulan": "Venezuela",
}
LABEL_FIXES: dict[str, str] = {"Venezulan": "Venezuelan", "Unknown": "Other"}  # upstream typo / placeholder


def aisle_for(ingredient_name: str) -> str:
    for aisle, pattern in AISLES:
        if pattern.search(ingredient_name):
            return aisle
    return "Other"


def classify_diet(ingredient_names: list[str], category: str | None) -> Diet:
    """Best-effort vegetarian/vegan flags. Trusts TheMealDB's own category first."""
    cat = (category or "").lower()
    if cat == "vegan":
        return Diet(vegetarian=True, vegan=True)
    has_meat = any(MEAT.search(n) or FISH.search(n) for n in ingredient_names)
    vegetarian = cat == "vegetarian" or not has_meat
    if has_meat:
        return Diet(vegetarian=False, vegan=False)
    has_animal = any(ANIMAL_PRODUCT.search(n) for n in ingredient_names)
    return Diet(vegetarian=vegetarian, vegan=vegetarian and not has_animal)


# --------------------------------------------------------------------------- #
# Instructions
# --------------------------------------------------------------------------- #

_MARKER_ONLY = re.compile(r"^\s*(?:step\s*)?\d+\s*[.):\-]?\s*$", re.I)
# "STEP 3 ...", "3. ...", "3) ...", "3: ..." but never "2.5 cups" (punctuation must be followed by a space).
_MARKER_PREFIX = re.compile(r"^\s*(?:step\s*\d+\s*[.):\-]?\s*|\d+\s*[.):]\s+)", re.I)
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")
_HOURS_MINS = re.compile(r"(\d+)\s*(?:hours?|hrs?)\s*(?:and\s*)?(\d+)\s*(?:minutes?|mins?)\b", re.I)
_DURATION = re.compile(r"(\d+)(?:\s*(?:-|–|to)\s*(\d+))?\s*(minutes?|mins?|hours?|hrs?)\b", re.I)


def parse_steps(text: str | None) -> list[Step]:
    if not text or not text.strip():
        return []

    lines: list[str] = []
    for raw in re.split(r"\r?\n", text):
        line = raw.strip()
        if not line or _MARKER_ONLY.match(line):
            continue
        line = _MARKER_PREFIX.sub("", line).strip()
        if line:
            lines.append(line)

    # A single wall of text is split into sentences so cook mode stays usable.
    if len(lines) <= 2 and any(len(line) > 280 for line in lines):
        sentences = [s.strip() for line in lines for s in _SENTENCE_SPLIT.split(line)]
        lines = []
        for s in sentences:
            if lines and len(s) < 25:  # glue fragments like "Stir well." onto the previous step
                lines[-1] = f"{lines[-1]} {s}"
            elif s:
                lines.append(s)

    return [Step(text=line, minutes=extract_minutes(line)) for line in lines]


def extract_minutes(step: str) -> int | None:
    """First duration mentioned in a step, in minutes (upper bound of a range)."""
    combo = _HOURS_MINS.search(step)
    if combo:
        total = int(combo.group(1)) * 60 + int(combo.group(2))
        return total if 0 < total <= 24 * 60 else None
    m = _DURATION.search(step)
    if not m:
        return None
    value = int(m.group(2) or m.group(1))
    minutes = value * 60 if m.group(3).lower().startswith("h") else value
    return minutes if 0 < minutes <= 24 * 60 else None


# --------------------------------------------------------------------------- #
# Public converters
# --------------------------------------------------------------------------- #


def _clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def summary_from(raw: dict[str, Any]) -> RecipeSummary:
    return RecipeSummary(
        id=str(raw["idMeal"]),
        name=_clean(raw.get("strMeal")),
        image=_clean(raw.get("strMealThumb")) or None,
    )


def recipe_from(raw: dict[str, Any]) -> Recipe:
    ingredients: list[Ingredient] = []
    for i in range(1, 21):
        name = _clean(raw.get(f"strIngredient{i}"))
        if not name:
            continue
        ingredients.append(
            Ingredient(name=name, measure=_clean(raw.get(f"strMeasure{i}")), aisle=aisle_for(name))
        )

    tags = [t.strip() for t in _clean(raw.get("strTags")).split(",") if t.strip()]
    category = _clean(raw.get("strCategory")) or None

    return Recipe(
        id=str(raw["idMeal"]),
        name=_clean(raw.get("strMeal")),
        image=_clean(raw.get("strMealThumb")) or None,
        area=_clean(raw.get("strArea")) or None,
        category=category,
        tags=tags,
        youtube=_clean(raw.get("strYoutube")) or None,
        source=_clean(raw.get("strSource")) or None,
        ingredients=ingredients,
        steps=parse_steps(raw.get("strInstructions")),
        diet=classify_diet([i.name for i in ingredients], category),
    )
