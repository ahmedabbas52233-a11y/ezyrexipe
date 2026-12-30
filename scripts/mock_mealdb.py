"""Run a local fake of TheMealDB so you can develop or demo Ezyrexipe offline.

    python scripts/mock_mealdb.py                      # terminal 1
    MEALDB_BASE_URL=http://127.0.0.1:9777 python -m ezyrexipe   # terminal 2  (PowerShell: $env:MEALDB_BASE_URL=...)

The data is the same invented fixture set the test-suite uses.
"""

from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tests import fake_mealdb  # noqa: E402

PORT = int(os.environ.get("MOCK_PORT", 9777))
PALETTE = ["#ff6b35", "#f5b84b", "#4cc38a", "#5b8def", "#b266e0", "#e5568a"]


def picture(meal: dict) -> bytes:
    """A generated SVG 'photo', so the demo needs no image hosting."""
    colour = PALETTE[int(meal["idMeal"]) % len(PALETTE)]
    return (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 400 300'>"
        f"<defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'><stop offset='0' stop-color='{colour}'/>"
        "<stop offset='1' stop-color='#1c1c36'/></linearGradient></defs>"
        "<rect width='400' height='300' fill='url(#g)'/>"
        "<circle cx='200' cy='150' r='96' fill='#fff' fill-opacity='.9'/>"
        f"<circle cx='200' cy='150' r='70' fill='{colour}'/>"
        "<circle cx='178' cy='132' r='14' fill='#fff' fill-opacity='.55'/></svg>"
    ).encode()


PICTURES = {m["idMeal"]: picture(m) for m in fake_mealdb.MEALS}
for _meal in fake_mealdb.MEALS:
    _meal["strMealThumb"] = f"http://127.0.0.1:{PORT}/images/{_meal['idMeal']}.svg"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        url = urlparse(self.path)
        if url.path.startswith("/images/"):
            name = url.path.split("/")[2].removesuffix(".svg")
            body = PICTURES.get(name)
            self.send_response(200 if body else 404)
            self.send_header("Content-Type", "image/svg+xml")
            self.end_headers()
            self.wfile.write(body or b"")
            return
        params = {k: v[0] for k, v in parse_qs(url.query).items()}
        body = json.dumps(fake_mealdb.respond(url.path.rsplit("/", 1)[-1], params)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass


if __name__ == "__main__":
    print(f"Fake TheMealDB on http://127.0.0.1:{PORT}")
    HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
