"""An in-memory stand-in for TheMealDB, used by the tests and by scripts/mock_mealdb.py.

The recipes are invented fixtures; they only mimic the shape of the real API
(including its quirks: null for "no results", padded blanks, ``STEP n`` markers).
"""

from __future__ import annotations

import random
from typing import Any

IMAGE_BASE = "https://img.test/meals"


def _meal(
    id_: int,
    name: str,
    area: str,
    category: str,
    ingredients: list[tuple[str, str]],
    instructions: str,
    tags: str | None = None,
) -> dict[str, Any]:
    meal: dict[str, Any] = {
        "idMeal": str(id_),
        "strMeal": name,
        "strMealThumb": f"{IMAGE_BASE}/{id_}.jpg",
        "strCategory": category,
        "strArea": area,
        "strInstructions": instructions,
        "strTags": tags,
        "strYoutube": f"https://www.youtube.com/watch?v=fixture{id_}",
        "strSource": None,
    }
    for i in range(1, 21):
        name_i, measure_i = ingredients[i - 1] if i <= len(ingredients) else ("", "")
        meal[f"strIngredient{i}"] = name_i if name_i else ("" if i % 2 else None)
        meal[f"strMeasure{i}"] = measure_i if name_i else " "
    return meal


MEALS: list[dict[str, Any]] = [
    _meal(
        1001,
        "Slow Beef Lasagne",
        "Italian",
        "Beef",
        [
            ("Minced Beef", "500g"),
            ("Lasagne Sheets", "9"),
            ("Tomato Passata", "700ml"),
            ("Onion", "1 chopped"),
            ("Garlic", "2 cloves"),
            ("Mozzarella", "200g"),
            ("Salt", "1 tsp"),
        ],
        "STEP 1\r\nHeat oil in a pan and fry the onion for 8-10 minutes until soft.\r\n"
        "STEP 2\r\nAdd the beef and garlic and brown well.\r\n"
        "STEP 3\r\nLayer sauce and sheets, top with mozzarella, bake for 45 minutes.",
        "Pasta,Baking",
    ),
    _meal(
        1002,
        "Spaghetti Aglio e Olio",
        "Italian",
        "Vegan",
        [
            ("Spaghetti", "400g"),
            ("Garlic", "6 cloves"),
            ("Olive Oil", "80ml"),
            ("Chilli Flakes", "1 tsp"),
            ("Parsley", "handful"),
        ],
        "1. Boil the spaghetti for 10 minutes.\r\n2. Gently warm garlic in oil.\r\n3. Toss everything together.",
        "Pasta,Quick",
    ),
    _meal(
        1003,
        "Chicken Tikka Masala",
        "Indian",
        "Chicken",
        [
            ("Chicken Breast", "600g"),
            ("Yogurt", "150g"),
            ("Garam Masala", "2 tsp"),
            ("Tomato Puree", "3 tbs"),
            ("Double Cream", "100ml"),
            ("Ginger", "1 tbs"),
        ],
        "Marinate the chicken in yogurt and spices for 1 hour. Grill until charred, about 12 minutes. "
        "Simmer the sauce with tomato puree and cream for 20 minutes. Combine and serve with rice. "
        "Garnish with fresh coriander and a squeeze of lemon. Leave to rest before serving to the table.",
        "Curry,Spicy",
    ),
    _meal(
        1004,
        "Saag Paneer",
        "Indian",
        "Vegetarian",
        [("Spinach", "500g"), ("Paneer", "250g"), ("Onion", "1"), ("Cumin Seeds", "1 tsp")],
        "Blanch the spinach for 2 minutes and blend. Fry the paneer until golden. Combine and simmer for 10 minutes.",
        "Curry",
    ),
    _meal(
        1005,
        "Tonkotsu Ramen",
        "Japanese",
        "Pork",
        [
            ("Pork Belly", "400g"),
            ("Ramen Noodles", "4 portions"),
            ("Soy Sauce", "3 tbs"),
            ("Eggs", "4"),
            ("Spring Onion", "3"),
        ],
        "Simmer the pork for 2 hours until tender. Boil the eggs for 6 minutes. Assemble bowls.",
        "Soup,Noodles",
    ),
    _meal(
        1006,
        "Salmon Teriyaki",
        "Japanese",
        "Seafood",
        [("Salmon Fillets", "4"), ("Soy Sauce", "4 tbs"), ("Mirin", "3 tbs"), ("Honey", "1 tbs")],
        "Mix the glaze. Pan-fry the salmon for 4 minutes per side, then brush with glaze.",
        None,
    ),
    _meal(
        1007,
        "Coq au Vin",
        "French",
        "Chicken",
        [("Chicken Thighs", "8"), ("Bacon", "150g"), ("Red Wine", "750ml"), ("Mushrooms", "250g")],
        "Brown the chicken and bacon. Add wine and braise for 1 hour 30 minutes. Add mushrooms for the last 15 minutes.",
        "Braise",
    ),
    _meal(
        1008,
        "Tarte Tatin",
        "French",
        "Dessert",
        [("Apples", "8"), ("Butter", "100g"), ("Sugar", "150g"), ("Puff Pastry", "1 sheet")],
        "Caramelise the sugar and butter, add apples and cook for 15 minutes. Cover with pastry and bake 25-30 minutes.",
        "Sweet,Baking",
    ),
    _meal(
        1009,
        "Bean Burritos",
        "Mexican",
        "Vegetarian",
        [("Black Beans", "1 can"), ("Tortillas", "6"), ("Cheddar", "100g"), ("Salsa", "6 tbs")],
        "Warm the beans. Fill the tortillas with beans, cheese and salsa, fold and toast for 3 minutes.",
        "Quick",
    ),
    _meal(
        1010,
        "Graham Cracker Pie",
        "American",
        "Dessert",
        [("Graham Crackers", "200g"), ("Butter", "100g"), ("Cream Cheese", "300g"), ("Sugar", "80g")],
        "Crush crackers and mix with melted butter. Press into a tin, add filling and chill for 4 hours.",
        "Sweet",
    ),
    _meal(
        1011,
        "Lentil Dal",
        "Indian",
        "Vegan",
        [("Red Lentils", "250g"), ("Turmeric", "1 tsp"), ("Coconut Milk", "400ml"), ("Garlic", "3 cloves")],
        "Simmer the lentils with turmeric for 25 minutes. Stir in coconut milk and tempered garlic.",
        "Curry,Vegan",
    ),
    _meal(
        1012,
        "Mystery Stew",
        "Unknown",
        "Miscellaneous",
        [("Potato", "3"), ("Carrot", "2")],
        "Cook everything slowly.",
        None,
    ),
]

BY_ID = {m["idMeal"]: m for m in MEALS}
_SUMMARY_KEYS = ("idMeal", "strMeal", "strMealThumb")


def _summaries(meals: list[dict[str, Any]]) -> dict[str, Any]:
    return {"meals": [{k: m[k] for k in _SUMMARY_KEYS} for m in meals] or None}


def respond(endpoint: str, params: dict[str, str]) -> dict[str, Any]:
    """Mimic TheMealDB's JSON endpoints."""
    if endpoint == "list.php":
        if "a" in params:
            return {"meals": [{"strArea": a} for a in sorted({m["strArea"] for m in MEALS})]}
        if "c" in params:
            return {"meals": [{"strCategory": c} for c in sorted({m["strCategory"] for m in MEALS})]}
    if endpoint == "filter.php":
        if "a" in params:
            return _summaries([m for m in MEALS if m["strArea"].lower() == params["a"].lower()])
        if "c" in params:
            return _summaries([m for m in MEALS if m["strCategory"].lower() == params["c"].lower()])
        if "i" in params:
            needle = params["i"].replace("_", " ").lower()
            return _summaries(
                [
                    m
                    for m in MEALS
                    if any(needle in str(m[f"strIngredient{n}"] or "").lower() for n in range(1, 21))
                ]
            )
    if endpoint == "search.php" and "s" in params:
        q = params["s"].lower()
        return {"meals": [m for m in MEALS if q in m["strMeal"].lower()] or None}
    if endpoint == "lookup.php" and "i" in params:
        meal = BY_ID.get(params["i"])
        return {"meals": [meal] if meal else None}
    if endpoint == "random.php":
        return {"meals": [random.choice(MEALS)]}
    return {"meals": None}
