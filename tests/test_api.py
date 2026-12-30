from __future__ import annotations

import httpx
from fastapi.testclient import TestClient

from ezyrexipe.config import Settings
from ezyrexipe.main import create_app
from tests import fake_mealdb


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_areas_include_flags_and_friendly_label(client):
    areas = {a["name"]: a for a in client.get("/api/areas").json()}
    assert areas["Italian"]["flag"] == "🇮🇹"
    assert areas["Unknown"]["label"] == "Other"
    assert areas["Italian"]["country"] == "Italy"
    assert areas["Unknown"]["country"] == ""


def test_categories(client):
    assert "Dessert" in client.get("/api/categories").json()


def test_browse_by_area(client):
    data = client.get("/api/recipes", params={"area": "Italian"}).json()
    assert {r["id"] for r in data} == {"1001", "1002"}
    assert set(data[0]) == {"id", "name", "image"}


def test_browse_by_ingredient_accepts_spaces(client):
    data = client.get("/api/recipes", params={"ingredient": "chicken breast"}).json()
    assert [r["id"] for r in data] == ["1003"]


def test_unknown_area_is_an_empty_list_not_an_error(client):
    assert client.get("/api/recipes", params={"area": "Atlantis"}).json() == []


def test_requires_exactly_one_filter(client):
    assert client.get("/api/recipes").status_code == 422
    assert client.get("/api/recipes", params={"area": "Italian", "category": "Beef"}).status_code == 422


def test_rejects_suspicious_filter_values(client):
    assert client.get("/api/recipes", params={"area": "Italian&x=1;<script>"}).status_code == 422


def test_search_is_validated_and_normalised(client):
    assert client.get("/api/search", params={"q": "a"}).status_code == 422
    results = client.get("/api/search", params={"q": "lasagne"}).json()
    assert results[0]["name"] == "Slow Beef Lasagne"
    assert results[0]["steps"][0]["minutes"] == 10


def test_get_recipe_and_404(client):
    assert client.get("/api/recipes/1004").json()["diet"] == {"vegetarian": True, "vegan": False}
    assert client.get("/api/recipes/999999").status_code == 404
    assert client.get("/api/recipes/abc").status_code == 422


def test_batch_keeps_order_skips_unknown_and_dedupes(client):
    data = client.get("/api/recipes/batch", params={"ids": "1003,424242,1001,1003"}).json()
    assert [r["id"] for r in data] == ["1003", "1001"]


def test_batch_validation(client):
    assert client.get("/api/recipes/batch", params={"ids": ""}).status_code == 422
    assert client.get("/api/recipes/batch", params={"ids": "1,x"}).status_code == 422
    too_many = ",".join(str(i) for i in range(51))
    assert client.get("/api/recipes/batch", params={"ids": too_many}).status_code == 422


def test_random_returns_a_full_recipe(client):
    data = client.get("/api/random").json()
    assert data["ingredients"] and data["steps"]


def test_featured_is_unique_and_cached(client, upstream):
    first = client.get("/api/featured").json()
    assert len({r["id"] for r in first}) == len(first) > 0
    calls_after_first = len(upstream.calls)
    client.get("/api/featured")
    assert len(upstream.calls) == calls_after_first


def test_repeat_requests_hit_the_cache(client, upstream):
    for _ in range(5):
        client.get("/api/recipes", params={"area": "Italian"})
        client.get("/api/recipes/1001")
    assert upstream.calls.count("filter.php") == 1
    assert upstream.calls.count("lookup.php") == 1


def test_search_results_warm_the_recipe_cache(client, upstream):
    client.get("/api/search", params={"q": "tikka"})
    client.get("/api/recipes/1003")
    assert "lookup.php" not in upstream.calls


def test_upstream_outage_becomes_a_clean_502_after_retries(client, upstream):
    upstream.failing = True
    response = client.get("/api/recipes/1001")
    assert response.status_code == 502
    assert "unavailable" in response.json()["detail"]
    assert upstream.calls.count("lookup.php") == 3  # 1 try + 2 retries


def test_recovers_after_an_outage(client, upstream):
    upstream.failing = True
    assert client.get("/api/areas").status_code == 502
    upstream.failing = False
    assert client.get("/api/areas").status_code == 200  # failures are not cached


def test_garbage_upstream_json_is_handled(client, upstream):
    upstream.override = lambda request: httpx.Response(200, content=b"<html>oops</html>")
    assert client.get("/api/areas").status_code == 502


def test_security_and_cache_headers(client):
    response = client.get("/api/areas")
    assert "default-src 'self'" in response.headers["content-security-policy"]
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "max-age" in response.headers["cache-control"]
    assert "cache-control" not in client.get("/api/random").headers


def test_frontend_is_served_when_present(upstream, tmp_path):
    (tmp_path / "index.html").write_text("<h1>hello</h1>")
    app = create_app(
        Settings(base_url="https://mealdb.test/api", frontend_dir=tmp_path),
        transport=httpx.MockTransport(upstream),
    )
    with TestClient(app) as c:
        assert c.get("/").text == "<h1>hello</h1>"
        assert c.get("/api/health").status_code == 200


class TestImageProxy:
    PHOTO = "https://www.themealdb.com/images/media/meals/abc.jpg"

    def serve(self, upstream, handler):
        upstream.override = handler

    def test_returns_the_resized_copy_with_long_cache(self, client, upstream):
        seen = []

        def handler(request):
            seen.append(str(request.url))
            return httpx.Response(200, content=b"\xff\xd8jpeg", headers={"content-type": "image/jpeg"})

        self.serve(upstream, handler)
        response = client.get("/api/image", params={"u": self.PHOTO, "size": "medium"})
        assert response.status_code == 200
        assert response.headers["content-type"] == "image/jpeg"
        assert "immutable" in response.headers["cache-control"]
        assert seen == [f"{self.PHOTO}/medium"]

    def test_falls_back_to_the_original_file(self, client, upstream):
        def handler(request):
            if str(request.url).endswith("/medium"):
                return httpx.Response(404)
            return httpx.Response(200, content=b"img", headers={"content-type": "image/jpeg"})

        self.serve(upstream, handler)
        assert client.get("/api/image", params={"u": self.PHOTO}).status_code == 200

    def test_rejects_other_hosts_and_schemes(self, client):
        for bad in (
            "https://evil.example/x.jpg",
            "ftp://www.themealdb.com/x.jpg",
            "file:///etc/passwd",
            "//x",
        ):
            assert client.get("/api/image", params={"u": bad}).status_code == 422

    def test_refuses_non_images_and_missing_photos(self, client, upstream):
        self.serve(
            upstream, lambda r: httpx.Response(200, text="<html>", headers={"content-type": "text/html"})
        )
        assert client.get("/api/image", params={"u": self.PHOTO}).status_code == 404
        self.serve(upstream, lambda r: httpx.Response(404))
        assert client.get("/api/image", params={"u": self.PHOTO}).status_code == 404

    def test_follows_redirects_only_to_allowed_hosts(self, client, upstream):
        seen = []

        def handler(request):
            seen.append(str(request.url))
            if request.url.host == "www.themealdb.com":
                return httpx.Response(302, headers={"location": "http://169.254.169.254/latest/meta-data"})
            return httpx.Response(200, content=b"secret", headers={"content-type": "image/jpeg"})

        self.serve(upstream, handler)
        assert client.get("/api/image", params={"u": self.PHOTO}).status_code == 404
        assert all("169.254.169.254" not in url for url in seen)

    def test_follows_a_redirect_within_themealdb(self, client, upstream):
        def handler(request):
            if request.url.path.startswith("/images/media/meals/abc.jpg"):
                return httpx.Response(301, headers={"location": "https://themealdb.com/cdn/abc.jpg"})
            return httpx.Response(200, content=b"img", headers={"content-type": "image/jpeg"})

        self.serve(upstream, handler)
        assert client.get("/api/image", params={"u": self.PHOTO}).status_code == 200

    def test_refuses_oversized_images(self, client, upstream):
        big = b"0" * 4_000_001
        self.serve(
            upstream, lambda r: httpx.Response(200, content=big, headers={"content-type": "image/jpeg"})
        )
        assert client.get("/api/image", params={"u": self.PHOTO}).status_code == 404


def test_featured_shows_variety_before_repeating_a_cuisine(client):
    import random

    random.seed(7)
    shelf = client.get("/api/featured").json()
    areas = [r["area"] for r in shelf]
    cuisines_available = len({m["strArea"] for m in fake_mealdb.MEALS})
    # every cuisine that was drawn appears before any cuisine appears twice
    first_wave = areas[: min(len(set(areas)), cuisines_available)]
    assert len(set(first_wave)) == len(first_wave)
    assert len(set(areas)) >= min(4, cuisines_available)


def test_photos_are_cached_after_the_first_fetch(client, upstream):
    def handler(request):
        return httpx.Response(200, content=b"img", headers={"content-type": "image/jpeg"})

    upstream.override = handler
    url = "https://www.themealdb.com/images/media/meals/zzz.jpg"
    assert client.get("/api/image", params={"u": url, "size": "small"}).status_code == 200
    seen = len(upstream.calls)
    assert client.get("/api/image", params={"u": url, "size": "small"}).status_code == 200
    assert len(upstream.calls) == seen


def test_dishes_pages_through_the_whole_catalogue_without_repeats(client):
    first = client.get("/api/dishes", params={"limit": 5}).json()
    assert len(first["items"]) == 5 and first["total"] >= 10
    seen = {d["id"] for d in first["items"]}
    offset = 5
    while offset < first["total"]:
        page = client.get("/api/dishes", params={"offset": offset, "limit": 5}).json()
        ids = {d["id"] for d in page["items"]}
        assert not ids & seen
        seen |= ids
        offset += 5
    assert len(seen) == first["total"]


def test_dishes_neighbours_come_from_different_categories(client):
    ids = [d["id"] for d in client.get("/api/dishes", params={"limit": 6}).json()["items"]]
    cats = [next(m["strCategory"] for m in fake_mealdb.MEALS if m["idMeal"] == i) for i in ids]
    assert all(a != b for a, b in zip(cats, cats[1:], strict=False))


def test_dishes_validates_paging(client):
    assert client.get("/api/dishes", params={"limit": 500}).status_code == 422
    assert client.get("/api/dishes", params={"offset": -1}).status_code == 422


def test_interactive_docs_get_their_own_looser_policy(client):
    docs = client.get("/api/docs")
    assert docs.status_code == 200
    assert "cdn.jsdelivr.net" in docs.headers["content-security-policy"]
    # ...while the app itself stays locked down.
    assert "jsdelivr" not in client.get("/api/health").headers["content-security-policy"]
    assert "script-src 'self';" in client.get("/api/health").headers["content-security-policy"]
