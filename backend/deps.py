"""Shared FastAPI dependencies: settings, device client, stream manager."""

from __future__ import annotations

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database import get_db
from backend.hdhomerun.client import HDHomeRunClient
from backend.hdhomerun.streams import StreamManager
from backend.settings_store import AppSettings, load_settings


async def get_settings(db: AsyncSession = Depends(get_db)) -> AppSettings:
    return await load_settings(db)


def get_device(request: Request, settings: AppSettings = Depends(get_settings)) -> HDHomeRunClient:
    """Return a client for the configured device, reusing it (and its cache)
    until host/port change."""
    current: HDHomeRunClient | None = getattr(request.app.state, "device", None)
    if current is None or current.host != settings.hdhomerun_host or current.port != settings.hdhomerun_port:
        current = HDHomeRunClient(host=settings.hdhomerun_host, port=settings.hdhomerun_port)
        request.app.state.device = current
    return current


def get_streams(request: Request) -> StreamManager:
    return request.app.state.streams
