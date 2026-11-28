from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from backend import config
from backend.auth import get_current_user, require_admin
from backend.database import get_db
from backend.deps import get_settings
from backend.hdhomerun.client import cloud_discover
from backend.models import User
from backend.settings_store import AppSettings, save_settings

router = APIRouter(prefix="/api/settings", tags=["settings"])


class SettingsUpdate(BaseModel):
    hdhomerun_host: str | None = Field(default=None, max_length=255)
    hdhomerun_port: int | None = Field(default=None, ge=1, le=65535)
    max_streams: int | None = Field(default=None, ge=1, le=config.STREAM_LIMIT_CEILING)
    default_quality: str | None = None


@router.get("")
async def read_settings(settings: AppSettings = Depends(get_settings), _user: User = Depends(get_current_user)):
    return {**settings.as_dict(), "version": config.VERSION}


@router.put("")
async def update_settings(
    body: SettingsUpdate,
    db: AsyncSession = Depends(get_db),
    _admin: User = Depends(require_admin),
):
    updates = body.model_dump(exclude_none=True)
    if "hdhomerun_host" in updates:
        updates["hdhomerun_host"] = updates["hdhomerun_host"].strip()
    saved = await save_settings(db, updates)
    return {**saved.as_dict(), "version": config.VERSION}


@router.get("/discover")
async def discover_devices(_admin: User = Depends(require_admin)):
    """Find HDHomeRun devices on this network via SiliconDust's discovery service."""
    return {"devices": await cloud_discover()}
