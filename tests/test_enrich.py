from __future__ import annotations

import pytest

from ezyrexipe.enrich import (
    aisle_for,
    classify_diet,
    extract_minutes,
    parse_steps,
    recipe_from,
)

from . import fake_mealdb


class TestParseSteps:
    def test_removes_step_markers(self):
        steps = parse_steps("STEP 1\r\nChop the onion.\r\nSTEP 2\r\nFry it gently.")
        assert [s.text for s in steps] == ["Chop the onion.", "Fry it gently."]

    def test_strips_numbering_prefixes(self):
        steps = parse_steps("1. Boil water.\n2) Add pasta.\n3: Drain.")
        assert [s.text for s in steps] == ["Boil water.", "Add pasta.", "Drain."]

    def test_keeps_quantities_that_start_a_line(self):
        assert parse_steps("2 tbsp oil goes in the pan first.")[0].text.startswith("2 tbsp oil")
        assert parse_steps("2.5 cups of stock go in next.")[0].text.startswith("2.5 cups")

    def test_splits_a_wall_of_text_into_sentences(self):
        wall = " ".join(
            f"This is sentence number {i} of a very long paragraph about cooking dinner." for i in range(8)
        )
        assert len(parse_steps(wall)) > 4

    def test_glues_tiny_fragments(self):
        wall = (
            "Simmer the sauce gently on a low heat until it thickens and coats the back of a spoon nicely. "
            * 4
            + "Stir well. "
            + "Serve it hot with plenty of crusty bread on the side for everyone. " * 3
        )
        assert not any(s.text == "Stir well." for s in parse_steps(wall))

    @pytest.mark.parametrize("empty", [None, "", "   \n  "])
    def test_empty_input(self, empty):
        assert parse_steps(empty) == []


class TestExtractMinutes:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("Bake for 45 minutes.", 45),
            ("Simmer 8-10 mins", 10),
            ("Rest for 2 hours", 120),
            ("Braise for 1 hour 30 minutes", 90),
            ("Add 2.5 cups of stock and wait 5 min", 5),
            ("Cook until golden", None),
            ("Wait 0 minutes", None),
        ],
    )
    def test_cases(self, text, expected):
        assert extract_minutes(text) == expected


class TestDiet:
    def test_meat_is_not_vegetarian(self):
        assert classify_diet(["Chicken Breast", "Rice"], "Chicken").vegetarian is False

    def test_fish_is_not_vegetarian(self):
        assert classify_diet(["Salmon Fillets"], "Seafood").vegetarian is False

    def test_graham_is_not_ham(self):
        diet = classify_diet(["Graham Crackers", "Butter"], "Dessert")
        assert diet.vegetarian is True
        assert diet.vegan is False  # butter

    def test_chickpeas_are_not_chicken(self):
        assert classify_diet(["Chickpeas", "Tahini"], None).vegan is True

    def test_vegan_category_is_trusted(self):
        assert classify_diet(["Honey"], "Vegan").vegan is True

    def test_dairy_blocks_vegan(self):
        diet = classify_diet(["Spinach", "Paneer"], "Vegetarian")
        assert (diet.vegetarian, diet.vegan) == (True, False)


class TestAisles:
    @pytest.mark.parametrize(
        ("name", "aisle"),
        [
            ("Minced Beef", "Meat & Seafood"),
            ("Mozzarella", "Dairy & Eggs"),
            ("Spring Onion", "Produce"),
            ("Cumin Seeds", "Spices"),
            ("Soy Sauce", "Pantry"),
            ("Dragonfruit Elixir", "Other"),
        ],
    )
    def test_aisle(self, name, aisle):
        assert aisle_for(name) == aisle


class TestRecipeFrom:
    def test_normalises_a_real_shaped_payload(self):
        recipe = recipe_from(fake_mealdb.BY_ID["1001"])
        assert recipe.id == "1001"
        assert recipe.area == "Italian"
        assert recipe.tags == ["Pasta", "Baking"]
        assert [i.name for i in recipe.ingredients][:2] == ["Minced Beef", "Lasagne Sheets"]
        assert recipe.ingredients[0].aisle == "Meat & Seafood"
        assert len(recipe.steps) == 3
        assert recipe.steps[0].minutes == 10
        assert recipe.steps[2].minutes == 45

    def test_blank_and_null_ingredients_are_dropped(self):
        recipe = recipe_from(fake_mealdb.BY_ID["1012"])
        assert [i.name for i in recipe.ingredients] == ["Potato", "Carrot"]

    def test_no_invented_fields(self):
        fields = set(recipe_from(fake_mealdb.BY_ID["1001"]).model_dump())
        assert not fields & {"rating", "reviews", "calories", "cost", "time", "difficulty"}
