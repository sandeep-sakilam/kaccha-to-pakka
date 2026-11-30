"""One public service for platforms such as Railway: the web app at / and the API at /api, from one
image, so there is no reverse proxy or second public service to wire up. The VPS deploy (Caddy in
front of the API) does not use this module."""

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse

from app.main import create_app

SECURITY_HEADERS = {
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(self), microphone=(self), geolocation=(self)",
}


def build(web_dist: Path, api: FastAPI | None = None) -> FastAPI:
    api = api or create_app()
    root = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @root.middleware("http")
    async def headers(request: Request, call_next: Any) -> Response:
        response: Response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        return response

    root.mount("/api", api)

    @root.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @root.get("/.well-known/ktp-keys.json")
    def keys() -> dict[str, Any]:
        from app.modules.passport.api import keys as passport_keys

        return passport_keys()

    dist = web_dist.resolve()

    @root.get("/{path:path}", response_model=None)
    def web(path: str) -> FileResponse | JSONResponse:
        """Static files from the built web app; every other path is the single-page app."""
        index = dist / "index.html"
        if not index.is_file():
            return JSONResponse({"detail": "web app not built"}, status_code=503)
        target = (dist / path).resolve()
        if path and target.is_file() and target.is_relative_to(dist):
            cache = (
                "public, max-age=31536000, immutable" if path.startswith("assets/") else "no-cache"
            )
            return FileResponse(target, headers={"Cache-Control": cache})
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    return root


app = build(Path(os.environ.get("WEB_DIST", "/app/web_dist")))
