"""Read-only TV data: device info, channels, tuners, guide."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from backend.auth import get_current_user, require_admin
from backend.deps import get_device
from backend.hdhomerun.client import DeviceError, HDHomeRunClient
from backend.models import User

router = APIRouter(prefix="/api/tv", tags=["tv"])

# Only these fields leave the server — DeviceAuth is a credential for the
# SiliconDust cloud and stays server-side.
_DEVICE_FIELDS = (
    "FriendlyName",
    "ModelNumber",
    "FirmwareName",
    "FirmwareVersion",
    "DeviceID",
    "TunerCount",
    "BaseURL",
    "UpgradeAvailable",
)
_CHANNEL_FIELDS = ("GuideNumber", "GuideName", "HD", "Favorite", "DRM", "VideoCodec", "AudioCodec")


def _bad_gateway(exc: DeviceError) -> HTTPException:
    return HTTPException(status_code=502, detail=str(exc))


@router.get("/device")
async def device(dev: HDHomeRunClient = Depends(get_device), _user: User = Depends(get_current_user)):
    if not dev.host:
        return {"configured": False}
    try:
        info = await dev.discover()
    except DeviceError as exc:
        return {"configured": True, "online": False, "error": str(exc), "host": dev.host}
    return {"configured": True, "online": True, "host": dev.host, **{k: info[k] for k in _DEVICE_FIELDS if k in info}}


@router.get("/channels")
async def channels(dev: HDHomeRunClient = Depends(get_device), _user: User = Depends(get_current_user)):
    try:
        lineup = await dev.lineup()
    except DeviceError as exc:
        raise _bad_gateway(exc)
    out = [{k: ch[k] for k in _CHANNEL_FIELDS if k in ch} for ch in lineup]
    return {"channels": out}


@router.get("/tuners")
async def tuners(dev: HDHomeRunClient = Depends(get_device), _user: User = Depends(get_current_user)):
    try:
        return {"tuners": await dev.tuners()}
    except DeviceError as exc:
        raise _bad_gateway(exc)


@router.get("/guide")
async def guide(
    start: int | None = None,
    dev: HDHomeRunClient = Depends(get_device),
    _user: User = Depends(get_current_user),
):
    return await dev.guide(start)


@router.get("/lineup_status")
async def lineup_status(dev: HDHomeRunClient = Depends(get_device), _admin: User = Depends(require_admin)):
    try:
        return await dev.lineup_status()
    except DeviceError as exc:
        raise _bad_gateway(exc)


@router.post("/scan")
async def scan(dev: HDHomeRunClient = Depends(get_device), _admin: User = Depends(require_admin)):
    try:
        await dev.start_scan()
    except DeviceError as exc:
        raise _bad_gateway(exc)
    return {"ok": True}
