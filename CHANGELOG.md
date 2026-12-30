# Changelog

## Unreleased

### Fixed
- Desktop mode (`--desktop`) lost favourites, pantry and meal plan on every launch: it used a new random port each time (a new browser origin) and pywebview's private mode. It now uses a fixed port (8731) and persistent storage.
- Desktop mode could hang forever if the port was already in use; it now exits with a clear message.
- A request that was cancelled mid-load (for example a visitor closing the tab) made other visitors waiting on the same cached value fail with an error.
- The photo proxy followed redirects without re-checking the host. Every redirect hop is now checked against the allow-list.
- The interactive API docs at `/api/docs` were blank because of the app's strict Content-Security-Policy; they now get their own policy.
- The first visitor waited for the dish catalogue because start-up warmed the (unused) random shelf instead of it.
- "Show more dishes" could show the same dish twice after the server reshuffled its catalogue.
- Typing in the search box added a browser-history entry per pause, so Back needed many presses to leave the search.
- Screen readers are told how many dishes "Show more" added, and focus lands on the first new visible dish even with a diet filter on.

### Changed
- CI: least-privilege token, pip cache, concurrency cancel, timeout, and a formatting check.
- Added `.gitattributes` so line endings are normalised to LF.

## 1.0.0 – 2026-12-30

First public release. Merges the original Ezyrexipe web app and the EzyCuisine desktop prototype into one repository.

- FastAPI backend with caching, retries, normalisation and a photo proxy for TheMealDB
- Accessible web app: dishes catalogue, cuisines, search, pantry, cook mode, shopping list, meal planner
- Text-size settings and a high-contrast theme
- Installable PWA with offline app shell; optional desktop window (`--desktop`)
- Removed made-up ratings, calories, costs and the fake importer from the original prototype
