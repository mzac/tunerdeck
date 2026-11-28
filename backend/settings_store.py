"""Effective device/stream settings: env var > database > default."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend import config
from backend.models import Setting

QUALITIES = ("low", "medium", "high")


@dataclass
class AppSettings:
    hdhomerun_host: str
    hdhomerun_port: int
    max_streams: int
    default_quality: str
    # Names of fields pinned by environment variables (read-only in the UI).
    locked: list[str]

    def as_dict(self) -> dict:
        return asdict(self)


_DEFAULTS = {
    "hdhomerun_host": "",
    "hdhomerun_port": 80,
    "max_streams": 4,
    "default_quality": "medium",
}


def _clamp_streams(n: int) -> int:
    return max(1, min(config.STREAM_LIMIT_CEILING, n))


def _env_overrides() -> dict:
    env: dict = {}
    if config.ENV_HDHOMERUN_HOST is not None:
        env["hdhomerun_host"] = config.ENV_HDHOMERUN_HOST
    if config.ENV_HDHOMERUN_PORT is not None:
        env["hdhomerun_port"] = config.ENV_HDHOMERUN_PORT
    if config.ENV_MAX_STREAMS is not None:
        env["max_streams"] = config.ENV_MAX_STREAMS
    if config.ENV_DEFAULT_QUALITY in QUALITIES:
        env["default_quality"] = config.ENV_DEFAULT_QUALITY
    return env


async def load_settings(db: AsyncSession) -> AppSettings:
    rows = (await db.execute(select(Setting).where(Setting.key.in_(_DEFAULTS.keys())))).scalars().all()
    stored = {r.key: r.value for r in rows if r.value is not None}
    env = _env_overrides()

    values: dict = {}
    for key, default in _DEFAULTS.items():
        if key in env:
            values[key] = env[key]
        elif key in stored:
            values[key] = type(default)(stored[key])
        else:
            values[key] = default
    values["max_streams"] = _clamp_streams(int(values["max_streams"]))
    if values["default_quality"] not in QUALITIES:
        values["default_quality"] = "medium"
    return AppSettings(**values, locked=sorted(env.keys()))


async def save_settings(db: AsyncSession, updates: dict) -> AppSettings:
    env = _env_overrides()
    for key, value in updates.items():
        if key not in _DEFAULTS or key in env or value is None:
            continue
        if key == "max_streams":
            value = _clamp_streams(int(value))
        if key == "default_quality" and value not in QUALITIES:
            continue
        row = await db.get(Setting, key)
        if row is None:
            db.add(Setting(key=key, value=str(value)))
        else:
            row.value = str(value)
    await db.commit()
    return await load_settings(db)
