"""FastAPI application entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import __version__, db
from .api import router
from .config import settings
from .workers import scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)-7s %(name)s | %(message)s",
    datefmt="%H:%M:%S",
)
# httpx logs every request's full URL at INFO, and the FRED URL carries the API key.
for _name in ("httpx", "httpcore"):
    logging.getLogger(_name).setLevel(logging.WARNING)
log = logging.getLogger("argus")


@asynccontextmanager
async def lifespan(_: FastAPI):
    log.info("ARGUS-9 backend %s starting", __version__)
    await db.connect()
    scheduler.start()
    try:
        yield
    finally:
        await scheduler.stop()
        await db.disconnect()
        log.info("ARGUS-9 backend stopped")


app = FastAPI(
    title="ARGUS-9 Conflict Escalation Monitor",
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/")
async def root() -> dict[str, str]:
    return {"service": "argus-9", "version": __version__, "docs": "/docs"}
