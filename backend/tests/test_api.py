"""Checks that the app serves its routes with the installed FastAPI and Starlette."""

from __future__ import annotations

import asyncio

import httpx

from app.main import app


def _get(path: str, **headers: str) -> httpx.Response:
    async def run():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.get(path, headers=headers)

    return asyncio.run(run())


def test_root_and_methodology_respond():
    assert _get("/").json()["service"] == "argus-9"
    assert _get("/api/methodology").status_code == 200


def test_schema_lists_every_route():
    paths = _get("/openapi.json").json()["paths"]
    assert {"/", "/api/state", "/api/methodology", "/api/health"} <= set(paths)


def test_only_listed_origins_are_allowed():
    allowed = _get("/", Origin="http://localhost:5173")
    other = _get("/", Origin="http://evil.test")
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in other.headers
