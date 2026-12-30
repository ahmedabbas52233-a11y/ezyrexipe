"""End-to-end checks of the real UI in Chromium. Run with: pytest -m e2e"""

from __future__ import annotations

import re
import time
from pathlib import Path

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.e2e
SHOTS = Path(__file__).resolve().parents[2] / "docs" / "screenshots"


def shot(page: Page, name: str) -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(SHOTS / f"{name}.png"))


def wait_until(page: Page, expression: str, seconds: float = 10) -> None:
    """Poll a JS expression. (page.wait_for_function evals strings, which our strict CSP rightly blocks.)"""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if page.evaluate(expression):
            return
        page.wait_for_timeout(100)
    raise AssertionError(f"timed out waiting for: {expression}")


def cuisine(page: Page, country: str):
    """Open a cuisine page via the "All cuisines" list (the home page is dishes only)."""
    if "#/cuisines" not in page.url:
        nav(page, "cuisines")
    return page.locator("a.cuisine", has_text=country).first


def open_card(page: Page, name: str) -> None:
    page.locator(".card-main", has_text=name).first.click()
    expect(page.locator("#recipe-dialog[open] h2")).to_have_text(name)


def nav(page: Page, name: str) -> None:
    page.locator(f"a[data-nav='{name}']").click()


def set_pref(page: Page, key: str, value: str) -> None:
    nav(page, "settings")
    page.locator(f"#settings-dialog [data-pref='{key}'][data-value='{value}']").click()
    page.locator("#settings-dialog [data-act='close']").click()


# ------------------------------------------------------------------ browsing


def test_home_is_a_dish_showcase_without_cuisine_boxes(page: Page):
    expect(page.get_by_role("heading", name="What are we cooking today?")).to_be_visible()
    expect(page.get_by_role("heading", name="Dishes from around the world")).to_be_visible()
    assert page.locator("a.cuisine, .cuisines, #cuisine-q").count() == 0
    names = page.locator(".card-title").all_inner_texts()
    assert len(names) == 12 and len(set(names)) == 12  # the fake catalogue has 12 dishes
    shot(page, "home")


def test_show_more_loads_the_next_dishes_and_keeps_focus_there(page: Page):
    def first_five_only(route):
        body = route.fetch().json()
        route.fulfill(json={"total": body["total"], "items": body["items"][:5]})

    page.route("**/api/dishes?offset=0**", first_five_only)
    page.reload()
    expect(page.locator(".card")).to_have_count(5)
    expect(page.locator("#more-note")).to_have_text("Showing 5 of 12 dishes")
    page.get_by_role("button", name="Show more dishes").click()
    expect(page.locator(".card")).to_have_count(12)
    expect(page.get_by_role("button", name="Show more dishes")).to_have_count(0)
    expect(page.locator(".card-main").nth(5)).to_be_focused()


def test_show_more_never_repeats_a_dish(page: Page):
    everything: list[dict] = []

    def first_five(route):
        body = route.fetch().json()
        everything.extend(body["items"])
        route.fulfill(json={"total": body["total"], "items": body["items"][:5]})

    def overlapping(route):
        # The server reshuffled in between: the next page repeats two dishes that are already on screen.
        route.fulfill(json={"total": 12, "items": everything[3:8]})

    page.route("**/api/dishes?offset=0**", first_five)
    page.route("**/api/dishes?offset=5**", overlapping)
    page.reload()
    expect(page.locator(".card")).to_have_count(5)
    page.get_by_role("button", name="Show more dishes").click()
    expect(page.locator(".card")).to_have_count(8)
    ids = page.locator(".card-main").evaluate_all("els => els.map(e => e.dataset.open)")
    assert len(ids) == len(set(ids))
    expect(page.locator("#status")).to_have_text("3 more dishes loaded")
    expect(page.locator(".card-main").nth(5)).to_be_focused()


def test_all_cuisines_page_lists_cuisines_and_categories(page: Page):
    nav(page, "cuisines")
    expect(page.get_by_role("heading", name=re.compile("Cuisines \\(\\d+\\)"))).to_be_visible()
    expect(page.get_by_role("heading", name=re.compile("Categories \\(\\d+\\)"))).to_be_visible()
    expect(page.locator("a[data-nav='cuisines']")).to_have_attribute("aria-current", "page")
    page.get_by_role("link", name="Dessert").click()
    expect(page.locator(".card")).to_have_count(2)


def test_browse_a_cuisine_and_deep_link_survives_reload(page: Page):
    cuisine(page, "Italy").click()
    expect(page.get_by_role("heading", name=re.compile("Italian cuisine"))).to_be_visible()
    expect(page.get_by_text("Dishes from Italy")).to_be_visible()
    expect(page.locator(".card")).to_have_count(2)
    page.reload()
    expect(page.locator(".card")).to_have_count(2)
    page.get_by_role("link", name="← All cuisines").click()
    expect(page.get_by_role("heading", name=re.compile("Choose a cuisine"))).to_be_visible()


def test_search_and_empty_state(page: Page):
    page.fill("#search-input", "tikka")
    expect(page.locator(".card")).to_have_count(1)
    expect(page.locator(".card-title")).to_have_text("Chicken Tikka Masala")
    page.fill("#search-input", "zzzzzz")
    expect(page.get_by_role("heading", name="No recipes found")).to_be_visible()


def test_typing_a_search_does_not_fill_the_back_button_history(page: Page):
    page.fill("#search-input", "tikka")
    expect(page.locator(".card")).to_have_count(1)
    expect(page.locator(".card-title")).to_have_text("Chicken Tikka Masala")
    page.fill("#search-input", "dal")
    expect(page.locator(".card-title")).to_have_text("Lentil Dal")
    page.go_back()  # one Back press leaves the search entirely
    expect(page).not_to_have_url(re.compile("search"))
    expect(page.locator("#picks-title")).to_be_visible()


def test_diet_filter(page: Page):
    cuisine(page, "India").click()
    expect(page.locator(".card")).to_have_count(3)
    page.get_by_role("button", name="Vegan", exact=True).click()
    expect(page.locator(".card")).to_have_count(1)
    expect(page.locator(".card-title")).to_have_text("Lentil Dal")
    expect(page.get_by_role("button", name="Vegan", exact=True)).to_have_attribute("aria-pressed", "true")
    page.get_by_role("button", name="Vegetarian", exact=True).click()
    expect(page.locator(".card")).to_have_count(2)
    page.get_by_role("button", name="All dishes").click()
    expect(page.locator(".card")).to_have_count(3)


# ------------------------------------------------------------------ photos


def test_every_dish_shows_a_photo(page: Page):
    wait_until(page, "[...document.images].every(i => i.complete)")
    loaded = page.evaluate("[...document.querySelectorAll('.card img')].map(i => i.naturalWidth > 0)")
    assert loaded and all(loaded)
    assert page.evaluate(
        "[...document.querySelectorAll('.card img')].every(i => i.src.includes('/api/image'))"
    )


def test_a_broken_photo_falls_back_to_a_labelled_tile(browser, base_url):
    context = browser.new_context(
        viewport={"width": 1360, "height": 860}, service_workers="block"
    )  # empty cache
    page = context.new_page()
    page.route("**/api/image**", lambda route: route.fulfill(status=404, body="no"))
    page.goto(base_url)
    page.wait_for_selector(".card")
    # only the first card is checked: photos far below the fold are lazy and may not be requested yet
    expect(page.locator(".card img").first).to_have_class(re.compile("img-failed"))
    expect(page.locator(".card .tile").first).to_be_visible()
    expect(page.locator(".card .tile").first).to_have_text(re.compile(r"^[A-Z]$"))
    context.close()


# ------------------------------------------------------------------ recipe


def test_recipe_dialog_scale_and_units(page: Page):
    cuisine(page, "Italy").click()
    open_card(page, "Slow Beef Lasagne")
    amounts = page.locator("#recipe-dialog .ing .amount")
    expect(amounts.first).to_have_text("500 g")
    page.locator("#recipe-dialog [data-scale='2']").click()
    expect(amounts.first).to_have_text("1 kg")
    shot(page, "recipe")
    page.locator("#recipe-dialog [data-act='close']").click()
    set_pref(page, "units", "imperial")
    open_card(page, "Slow Beef Lasagne")
    page.locator("#recipe-dialog [data-scale='1']").click()
    expect(amounts.first).to_have_text("1.1 lb")


def test_method_tab_timers_and_cook_mode(page: Page):
    cuisine(page, "Italy").click()
    open_card(page, "Slow Beef Lasagne")
    page.get_by_role("tab", name=re.compile("Method")).click()
    expect(page.locator("#recipe-dialog .steps li")).to_have_count(3)
    page.get_by_role("button", name=re.compile("45 min timer")).click()
    expect(page.locator("#timer output")).to_have_text(re.compile(r"44:5\d|45:00"))
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Stop").click()
    expect(page.locator("#timer")).to_be_hidden()
    open_card(page, "Slow Beef Lasagne")
    page.get_by_role("button", name="Start cooking").click()
    expect(page.locator("#cook-dialog .cook-step-label")).to_have_text("Step 1 of 3")
    page.keyboard.press("ArrowRight")
    expect(page.locator("#cook-dialog .cook-step-label")).to_have_text("Step 2 of 3")
    page.get_by_role("button", name="Back").click()
    expect(page.locator("#cook-dialog .cook-step-label")).to_have_text("Step 1 of 3")
    shot(page, "cook-mode")
    page.get_by_role("button", name="Exit cooking").click()
    expect(page.locator("#cook-dialog")).not_to_be_visible()
    expect(page.locator("#recipe-dialog")).to_be_visible()


def test_random_dish_opens_a_recipe(page: Page):
    page.click("#random-btn")
    expect(page.locator("#recipe-dialog[open] h2")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator("#recipe-dialog")).not_to_be_visible()
    expect(page).not_to_have_url(re.compile("recipe"))


# ------------------------------------------------------------------ your kitchen


def test_favorites_persist_across_reload_by_id(page: Page):
    cuisine(page, "India").click()
    save = page.locator(".card", has_text="Saag Paneer").locator("[data-fav]")
    expect(save).to_contain_text("Save")
    save.click()
    expect(save).to_contain_text("Saved")
    expect(page.locator("#fav-count")).to_have_text("1")
    page.reload()
    nav(page, "favorites")
    expect(page.get_by_role("heading", name=re.compile("favorites", re.I))).to_be_visible()
    expect(page.locator(".card-title")).to_have_text("Saag Paneer")
    page.locator("[data-fav]").click()
    expect(page.get_by_role("heading", name="No favorites yet")).to_be_visible()


def test_shopping_list_groups_by_aisle_and_merges_duplicates(page: Page):
    for country, dish in (("Italy", "Slow Beef Lasagne"), ("India", "Saag Paneer")):
        page.goto(page.url.split("#")[0])
        cuisine(page, country).click()
        open_card(page, dish)
        page.get_by_role("button", name="Add all to list").click()
        page.locator("#recipe-dialog [data-act='close']").click()
    nav(page, "list")
    dialog = page.locator("#list-dialog")
    expect(dialog.locator(".aisle h3", has_text="Meat & Seafood")).to_be_visible()
    expect(dialog.locator(".aisle h3", has_text="Dairy & Eggs")).to_be_visible()
    assert dialog.locator(".list-item", has_text="Onion").count() == 1
    dialog.locator("[data-check]").first.check()
    shot(page, "shopping-list")


def test_pantry_ranks_recipes_by_overlap(page: Page):
    nav(page, "pantry")
    page.fill("#pantry-dialog input[name='item']", "garlic, cumin")
    page.keyboard.press("Enter")
    expect(page.locator("#pantry-dialog .pill")).to_have_count(2)
    page.get_by_role("button", name="Find recipes").click()
    expect(page.get_by_role("heading", name="Cook with what you have")).to_be_visible()
    expect(page.locator(".card").first).to_contain_text(re.compile(r"Uses \d of 2 of your ingredients"))


def test_planner_add_from_recipe_and_shop_for_week(page: Page):
    cuisine(page, "France").click()
    open_card(page, "Tarte Tatin")
    page.locator("#plan-day").select_option("Wed")
    page.get_by_role("button", name="Add to plan").click()
    page.locator("#recipe-dialog [data-act='close']").click()
    nav(page, "planner")
    expect(page.locator("#planner-dialog .slot.filled")).to_have_count(1)
    expect(page.locator("#planner-dialog .slot.filled")).to_contain_text("Tarte Tatin")
    page.get_by_role("button", name=re.compile("week's ingredients")).click()
    expect(page.locator("#list-count")).not_to_have_text("0")
    shot(page, "planner")


def test_untrusted_text_is_never_rendered_as_html(page: Page):
    nav(page, "pantry")
    page.fill("#pantry-dialog input[name='item']", '<img src=x onerror="window.__pwned=1">')
    page.keyboard.press("Enter")
    expect(page.locator("#pantry-dialog .pill")).to_contain_text("<img")
    assert page.evaluate("window.__pwned") is None


# ------------------------------------------------------------------ accessibility


def test_display_settings_text_size_and_themes_persist(page: Page):
    base = page.evaluate("parseFloat(getComputedStyle(document.documentElement).fontSize)")
    set_pref(page, "textSize", "xlarge")
    assert page.evaluate("parseFloat(getComputedStyle(document.documentElement).fontSize)") > base
    set_pref(page, "theme", "contrast")
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-theme", "contrast")
    expect(page.locator("html")).to_have_attribute("data-text", "xlarge")
    shot(page, "home-high-contrast-xlarge")


def test_touch_targets_are_at_least_44px(page: Page):
    small = page.evaluate(
        """[...document.querySelectorAll('a, button, input, select')]
            .filter(e => e.offsetParent && !e.closest('dialog') && !e.classList.contains('skip-link'))
            .map(e => [e.textContent.trim().slice(0, 24) || e.name, e.getBoundingClientRect()])
            .filter(([, r]) => r.height < 43.5 || r.width < 43.5)
            .map(([n, r]) => `${n} ${Math.round(r.width)}x${Math.round(r.height)}`)"""
    )
    assert not small, f"targets under 44px: {small}"


def test_keyboard_can_reach_and_open_a_dish(page: Page):
    page.keyboard.press("Tab")
    expect(page.get_by_role("link", name="Skip to content")).to_be_focused()
    page.locator(".card-main").first.focus()
    page.keyboard.press("Enter")
    expect(page.locator("#recipe-dialog[open]")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(".card-main").first).to_be_focused()  # focus returns to where it was


@pytest.mark.parametrize("theme", ["dark", "light", "contrast"])
def test_no_axe_violations_in_any_theme(page: Page, theme: str):
    set_pref(page, "theme", theme)
    axe = Axe()
    checks = {"home": None, "italy": "x"}
    for label, target in checks.items():
        if target:
            cuisine(page, "Italy").click()
            expect(page.locator(".card")).to_have_count(2)
        found = axe.run(page).response["violations"]
        assert not found, f"{theme}/{label}: " + "; ".join(
            f"{v['id']}: {v['nodes'][0]['html'][:90]}" for v in found
        )
    open_card(page, "Slow Beef Lasagne")
    found = axe.run(page).response["violations"]
    assert not found, f"{theme}/recipe: " + "; ".join(
        f"{v['id']}: {v['nodes'][0]['html'][:90]}" for v in found
    )


# ------------------------------------------------------------------ small screens, failures


def test_mobile_layout(browser, base_url):
    context = browser.new_context(viewport={"width": 390, "height": 800}, service_workers="block")
    page = context.new_page()
    page.goto(base_url)
    page.wait_for_selector(".card")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    for label in ("All cuisines", "Favorites", "Pantry", "Meal planner", "Shopping list", "Display"):
        expect(page.get_by_role("link", name=re.compile(label)).first).to_be_visible()
    expect(page.locator(".card").first).to_be_visible()  # dishes are right there, no menu to open
    shot(page, "mobile")
    context.close()


def test_api_failure_shows_retry(page: Page):
    page.route(
        "**/api/recipes?area=French",
        lambda route: route.fulfill(
            status=502, json={"detail": "The recipe service is unavailable. Try again shortly."}
        ),
    )
    cuisine(page, "France").click()
    expect(page.get_by_role("heading", name="Something went wrong")).to_be_visible()
    page.unroute("**/api/recipes?area=French")
    page.get_by_role("button", name="Try again").click()
    expect(page.locator(".card")).to_have_count(2)
