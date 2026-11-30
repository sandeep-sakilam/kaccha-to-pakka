"""The single hosted service: web app at /, API at /api (Railway and similar platforms)."""

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.serve import build


def _dist(tmp: Path) -> Path:
    (tmp / "assets").mkdir()
    (tmp / "index.html").write_text("<!doctype html><title>Kaccha to Pakka</title>")
    (tmp / "assets" / "app.js").write_text("console.log(1)")
    (tmp / "secret.txt").parent.mkdir(exist_ok=True)
    return tmp


def test_web_and_api_from_one_service(tmp_path: Path) -> None:
    c = TestClient(build(_dist(tmp_path)))
    assert c.get("/api/health").json()["status"] == "ok"
    assert c.get("/health").json() == {"status": "ok"}
    page = c.get("/passport/abc")  # a client-side route: the single-page app
    assert page.status_code == 200 and "Kaccha to Pakka" in page.text
    assert page.headers["Cache-Control"] == "no-cache"
    js = c.get("/assets/app.js")
    assert js.status_code == 200 and "immutable" in js.headers["Cache-Control"]
    assert c.get("/").headers["X-Frame-Options"] == "DENY"
    assert c.get("/.well-known/ktp-keys.json").json()["keys"][0]["alg"] == "Ed25519"
    assert c.get("/api/meta/sandbox").json()["any_sandbox"] is True


def test_no_files_outside_the_web_build(tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("index")
    (tmp_path / "private.txt").write_text("do not serve")
    c = TestClient(build(dist))
    r = c.get("/..%2Fprivate.txt")
    assert "do not serve" not in r.text


def test_missing_web_build_says_so(tmp_path: Path) -> None:
    assert TestClient(build(tmp_path / "none")).get("/").status_code == 503


def test_platform_database_urls_use_psycopg() -> None:
    for given in ("postgres://u:p@h:5432/db", "postgresql://u:p@h:5432/db"):
        assert Settings(database_url=given).database_url == "postgresql+psycopg://u:p@h:5432/db"
    already = "postgresql+psycopg://u:p@h/db"
    assert Settings(database_url=already).database_url == already
