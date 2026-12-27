"""Checks that secrets stay out of logs and config, and downloads stay bounded."""

from __future__ import annotations

import asyncio
import io
import logging
import re
import zipfile
from pathlib import Path

import httpx
import pytest

from app import main  # noqa: F401 - importing it applies the logging setup
from app.config import Settings
from app.workers import fred, gdelt

ROOT = Path(__file__).resolve().parents[2]
KEY = "test-key-that-must-not-be-logged"


def _zip(name: str, data: bytes) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(name, data)
    return buf.getvalue()


def _use_transport(monkeypatch, handler) -> None:
    real = httpx.AsyncClient
    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw)
    )


def _refuse(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError(f"could not reach {request.url}", request=request)


@pytest.mark.parametrize(
    "handler",
    [
        lambda r: httpx.Response(200, json={"observations": [{"value": "17.5"}]}),
        lambda r: httpx.Response(403),
        _refuse,
    ],
    ids=["success", "http-error", "network-error"],
)
def test_fred_key_is_never_logged(monkeypatch, caplog, handler):
    sent = []

    def record(request):
        sent.append(str(request.url))
        return handler(request)

    async def nothing(*_args):
        return None

    _use_transport(monkeypatch, record)
    monkeypatch.setattr(fred.settings, "fred_api_key", KEY)
    for name in ("set_indicator_live", "save_telemetry", "save_log"):
        monkeypatch.setattr(fred.db, name, nothing)
    # The root level only: raising httpx's own level would hide what this checks.
    caplog.set_level(logging.INFO)
    asyncio.run(fred.ingest_fred())

    assert KEY in sent[0]
    assert "FRED" in caplog.text
    assert KEY not in caplog.text


def test_normal_export_still_loads(monkeypatch):
    files = {
        "/lastupdate.txt": b"1 abc http://gdelt.test/export.CSV.zip\n",
        "/export.CSV.zip": _zip("export.CSV", b"a\tb\n"),
    }
    _use_transport(monkeypatch, lambda r: httpx.Response(200, content=files[r.url.path]))
    monkeypatch.setattr(gdelt.settings, "gdelt_lastupdate_url", "http://gdelt.test/lastupdate.txt")

    async def run():
        async with httpx.AsyncClient() as client:
            return await gdelt._fetch_latest_csv(client)

    assert asyncio.run(run()) == b"a\tb\n"


def test_oversized_download_stops_early(monkeypatch):
    sent = 0

    async def endless():
        nonlocal sent
        while sent < 1000:
            sent += 1
            yield b"x" * 1024

    _use_transport(monkeypatch, lambda r: httpx.Response(200, content=endless()))

    async def run():
        async with httpx.AsyncClient() as client:
            await gdelt._get_capped(client, "http://gdelt.test/big", 10 * 1024)

    with pytest.raises(ValueError, match="over"):
        asyncio.run(run())
    assert sent < 20


def test_zip_bomb_is_refused():
    bomb = _zip("export.CSV", b"0" * 5_000_000)
    assert len(bomb) < 10_000
    with pytest.raises(ValueError, match="unpacks"):
        gdelt._unzip_csv(bomb, 1_000_000)


def test_csv_exactly_at_the_limit_is_accepted():
    assert len(gdelt._unzip_csv(_zip("export.CSV", b"0" * 1000), 1000)) == 1000


def test_database_is_local_and_needs_a_password():
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert re.findall(r'"([^"]*:5432)"', compose) == ["127.0.0.1:5432:5432"]
    assert compose.count("${POSTGRES_PASSWORD:?") == 2
    assert "argus:argus" not in compose


def test_env_password_reaches_the_database_url(monkeypatch, tmp_path):
    for name in ("DATABASE_URL", "POSTGRES_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    text = (ROOT / ".env.template").read_text(encoding="utf-8")
    env = tmp_path / ".env"
    env.write_text(text.replace("POSTGRES_PASSWORD=\n", "POSTGRES_PASSWORD=abc123\n"), encoding="utf-8")
    assert Settings(_env_file=env).database_url == "postgresql://argus:abc123@localhost:5432/argus9"
