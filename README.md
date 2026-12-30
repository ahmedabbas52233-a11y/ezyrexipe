# Ezyrexipe

[![CI](https://github.com/ahmedabbas52233-a11y/ezyrexipe/actions/workflows/ci.yml/badge.svg)](https://github.com/ahmedabbas52233-a11y/ezyrexipe/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

**Find something to cook.** Browse dishes from around the world, cook with what is already in your pantry, plan your week and
build a shopping list. A small FastAPI service plus a dependency-free web app that installs as a PWA, with an optional desktop window.
Built to be easy to read and easy to use: large text, labelled buttons, keyboard and screen-reader support, and a high-contrast theme.

Recipe data and photos come from [TheMealDB](https://www.themealdb.com/) (free tier). Ezyrexipe is not affiliated with it.

| Home | Recipe | High contrast, extra-large text |
|---|---|---|
| ![Home](docs/screenshots/home.png) | ![Recipe](docs/screenshots/recipe.png) | ![High contrast](docs/screenshots/home-high-contrast-xlarge.png) |

| Cook mode | Meal planner | Phone |
|---|---|---|
| ![Cook mode](docs/screenshots/cook-mode.png) | ![Planner](docs/screenshots/planner.png) | ![Mobile](docs/screenshots/mobile.png) |

## Features

- **Dishes first**: the home page is a varied mix of cuisines and categories with photos, and "Show more dishes" pages through the whole catalogue
- **Browse by country** on the *All cuisines* page, by category, by name search, or with *Random dish*
- **Recipe view**: scale ½×–3×, metric ⇄ US units, tick off ingredients, share, video and source links
- **Pantry**: list what you have and get dishes ranked by how many of your ingredients they use
- **Cook mode**: one step at a time, keyboard arrows, screen stays awake, built-in step timers
- **Shopping list** grouped by supermarket aisle, merges duplicates, printable
- **Weekly meal planner** that can add the whole week's ingredients to the list
- **Vegetarian / vegan filter**, worked out from ingredient names and labelled as such
- Favorites, pantry, list and plan are saved **by recipe id** in the browser, so they survive restarts
- Installable PWA with an offline app shell

### Accessibility

- 18px base text, adjustable to 21px or 24px; every button has a visible text label; touch targets are at least 44px
- Dark, light and **high-contrast** themes (WCAG AA everywhere, checked automatically with axe in all three)
- Skip link, landmarks, focus moves to the page heading on navigation, results are announced to screen readers, visible focus rings
- Honours `prefers-reduced-motion` and forced-colors mode
- Dish photos fall back to a coloured tile with the dish's initial, so a card is never an empty box

## Quick start

Requires Python 3.11+.

```bash
git clone https://github.com/ahmedabbas52233-a11y/ezyrexipe.git
cd ezyrexipe
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .
python -m ezyrexipe                # http://127.0.0.1:8000
```

Desktop window instead of a browser tab:

```bash
pip install -e ".[desktop]"
python -m ezyrexipe --desktop      # port 8731; falls back to your browser if pywebview is unavailable
```

No internet? Run against a built-in fake of TheMealDB:

```bash
python scripts/mock_mealdb.py &                                       # terminal 1
MEALDB_BASE_URL=http://127.0.0.1:9777 python -m ezyrexipe             # terminal 2
# PowerShell: $env:MEALDB_BASE_URL="http://127.0.0.1:9777"
```

### Docker and deployment

```bash
docker build -t ezyrexipe .
docker run -p 8000:8000 ezyrexipe
```

The app has a Python backend, so it needs a host that runs containers or Python (Render, Fly.io, Railway, any VPS).
GitHub Pages alone cannot serve it. Set `PORT` if your host requires it.

| Environment variable | Purpose | Default |
|---|---|---|
| `MEALDB_BASE_URL` | upstream API (for testing or a premium key) | TheMealDB free endpoint |
| `MEALDB_TIMEOUT` | upstream timeout in seconds | `10` |
| `EZYREXIPE_FRONTEND` | folder holding the web app | `./frontend` |

## How it works

```
browser ──► FastAPI ──► TheMealDB
 static UI    cache, retries, normalising, photo proxy, security headers
```

An earlier version of this project made about 130 requests to TheMealDB from the browser on every page load.
Now the browser makes a few calls to `/api/...`. The server fetches in parallel, caches (24 h for lists, 6 h for recipes, 1 h for the
catalogue), deduplicates concurrent requests, retries failures and returns clean JSON: ingredients with their supermarket aisle,
numbered steps with detected timings, and vegetarian/vegan flags. Dish photos are served through `/api/image`, which only allows
TheMealDB hosts, so browsers never hit hotlink, referrer or mixed-content problems.
Interactive API docs are at `/api/docs`.

| Endpoint | Purpose |
|---|---|
| `GET /api/dishes?offset=&limit=` | the whole catalogue, paged and varied |
| `GET /api/areas`, `/api/categories` | cuisines (with country and flag) and categories |
| `GET /api/featured`, `/api/random` | a random shelf, a random dish |
| `GET /api/recipes?area=\|category=\|ingredient=` | summaries (exactly one filter) |
| `GET /api/search?q=` | search by name |
| `GET /api/recipes/{id}`, `/api/recipes/batch?ids=1,2` | full recipes |
| `GET /api/image?u=&size=` | dish photo proxy (cached) |
| `GET /api/health` | liveness check |

The frontend is plain ES modules with no build step and no runtime dependencies. It runs under a strict
Content-Security-Policy (no inline script or style), escapes all recipe text, and uses hash routing so every view is a link.

## Project layout

```
ezyrexipe/   FastAPI app: client for TheMealDB, caching, enrichment, schemas
frontend/    the web app (HTML, CSS, ES modules, service worker, manifest)
tests/       backend tests, JS unit tests, and browser tests (tests/e2e)
scripts/     mock_mealdb.py, a local fake of TheMealDB
```

## Tests

```bash
pip install -e ".[dev]"
pytest                                  # backend tests
node --test tests/js/measure.test.mjs   # unit conversion
playwright install chromium
pytest -m e2e tests/e2e                 # real-browser tests incl. an axe accessibility audit
ruff check .
```

CI runs all of the above on every push.

## Limitations

- Recipes come from TheMealDB's free tier: a few hundred dishes, no nutrition data, and community-written instructions of varying quality.
- Vegetarian / vegan flags are inferred from ingredient names. Always check labels if it matters for allergies or diet.
- The pantry search uses one ingredient filter per item (a free-tier limit) and ranks the combined results.

## Contributing

Issues and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE). Recipe data and images belong to TheMealDB and its contributors.
