# Contributing

Thanks for helping! Small, focused pull requests are easiest to review.

## Set up

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
playwright install chromium
```

## Before you open a pull request

```bash
ruff format . && ruff check .
pytest
node --test tests/js/measure.test.mjs
pytest -m e2e tests/e2e
```

## Guidelines

- **No invented data.** Show only what TheMealDB provides or what can be derived honestly from it.
- **Accessibility is a requirement.** New UI needs visible text labels, keyboard support, AA contrast, and must pass the axe test in all three themes.
- **Keep the CSP strict.** No inline scripts or styles; use classes and external files.
- **Escape everything.** Use the `html` template tag in `frontend/js/dom.js`; use `raw()` only for markup you wrote.
- Add or update tests with every behaviour change.
