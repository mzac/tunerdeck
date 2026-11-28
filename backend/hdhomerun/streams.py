"""Live stream sessions: one ffmpeg process per watched tile, output as HLS.

Why HLS (and not fMP4-over-WebSocket like UHLD)?
    iPhone Safari has no Media Source Extensions, so the only thing that plays
    live video on every browser — Safari/iOS natively, Chrome/Firefox/Edge/
    Opera via hls.js — is HLS. It is also plain HTTP, so it passes through any
    reverse proxy or Kubernetes ingress without WebSocket configuration.

Pipeline per session:
    HDHomeRun (MPEG-TS, MPEG-2/AC-3, often 1080i)
      → ffmpeg: deinterlace, scale, H.264 + AAC
      → HLS playlist + 2 s .ts segments in HLS_DIR/<session-id>/
      → served by FastAPI to the authenticated owner

Sessions nobody is fetching (tab closed, phone locked) are reaped after
STREAM_IDLE_TIMEOUT seconds so tuners are released.
"""

from __future__ import annotations

import asyncio
import logging
import os
import shutil
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

PLAYLIST_NAME = "index.m3u8"
SEGMENT_SECONDS = 2
# Segments kept on disk per stream: 30 × 2 s = 60 s, so a paused viewer can
# resume where they left off. ~15 MB per stream at medium quality.
HLS_WINDOW_SEGMENTS = 30


@dataclass(frozen=True)
class QualityProfile:
    name: str
    max_height: int
    video_bitrate: str
    max_fps: int = 30


QUALITY_PROFILES: dict[str, QualityProfile] = {
    "low": QualityProfile("low", 360, "800k"),
    "medium": QualityProfile("medium", 540, "1800k"),
    "high": QualityProfile("high", 720, "3500k"),
}


class StreamLimitError(Exception):
    """All stream slots (or tuners) are in use."""


def build_ffmpeg_cmd(ffmpeg: str, source_url: str, out_dir: Path, quality: str, preset: str = "veryfast") -> list[str]:
    """Build the ffmpeg argv for one HLS session. Pure function — unit tested."""
    q = QUALITY_PROFILES.get(quality, QUALITY_PROFILES["medium"])
    bitrate_k = int(q.video_bitrate.rstrip("k"))
    gop = q.max_fps * SEGMENT_SECONDS
    vf = ",".join(
        [
            # Broadcast TV is usually 1080i/480i: deinterlace only interlaced frames.
            "yadif=mode=send_frame:parity=auto:deint=interlaced",
            # Downscale only — never upscale SD channels.
            rf"scale=w=-2:h=min(ih\,{q.max_height})",
            f"fps={q.max_fps}",
            "format=yuv420p",
        ]
    )
    return [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostdin",
        "-fflags",
        "+genpts+discardcorrupt",
        "-analyzeduration",
        "2000000",
        "-probesize",
        "2000000",
        "-i",
        source_url,
        "-map",
        "0:v:0",
        "-map",
        "0:a:0?",
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-preset",
        preset,
        "-tune",
        "zerolatency",
        "-profile:v",
        "main",
        "-level:v",
        "4.0",
        "-b:v",
        q.video_bitrate,
        "-maxrate",
        q.video_bitrate,
        "-bufsize",
        f"{bitrate_k * 2}k",
        "-g",
        str(gop),
        "-keyint_min",
        str(gop),
        "-sc_threshold",
        "0",
        "-c:a",
        "aac",
        "-b:a",
        "128k",
        "-ac",
        "2",
        "-ar",
        "48000",
        "-f",
        "hls",
        "-hls_time",
        str(SEGMENT_SECONDS),
        "-hls_list_size",
        "6",
        "-hls_flags",
        "delete_segments+independent_segments+omit_endlist+temp_file",
        "-hls_segment_type",
        "mpegts",
        "-hls_segment_filename",
        str(out_dir / "seg_%05d.ts"),
        str(out_dir / PLAYLIST_NAME),
    ]


def explain_ffmpeg_error(lines: list[str], returncode: int | None) -> str:
    """Turn ffmpeg stderr into a message a viewer can understand."""
    text = " ".join(lines)
    if "503" in text or "Service Unavailable" in text:
        return "All tuners are busy — stop another stream and try again."
    if "404" in text or "Not Found" in text:
        return "This channel is not available right now."
    if "Connection refused" in text or "timed out" in text.lower():
        return "Could not reach the HDHomeRun."
    if lines:
        return f"Stream failed: {lines[-1][:200]}"
    return f"Stream ended unexpectedly (ffmpeg exit {returncode})."


@dataclass
class StreamSession:
    id: str
    username: str
    channel: str
    channel_name: str
    quality: str
    source_url: str
    out_dir: Path
    started_at: float = field(default_factory=time.time)
    last_access: float = field(default_factory=time.monotonic)
    proc: asyncio.subprocess.Process | None = None
    error: str | None = None
    stderr_tail: deque[str] = field(default_factory=lambda: deque(maxlen=20))
    _tasks: list[asyncio.Task] = field(default_factory=list)

    @property
    def playlist_path(self) -> Path:
        return self.out_dir / PLAYLIST_NAME

    @property
    def running(self) -> bool:
        return self.proc is not None and self.proc.returncode is None

    def touch(self) -> None:
        self.last_access = time.monotonic()

    def public(self) -> dict:
        return {
            "id": self.id,
            "username": self.username,
            "channel": self.channel,
            "channel_name": self.channel_name,
            "quality": self.quality,
            "started_at": int(self.started_at),
            "running": self.running,
            "error": self.error,
            "playlist": f"/api/streams/{self.id}/{PLAYLIST_NAME}",
        }


class StreamManager:
    def __init__(self, hls_root: Path, ffmpeg: str = "ffmpeg", idle_timeout: int = 30, preset: str = "veryfast"):
        self.hls_root = hls_root
        self.ffmpeg = ffmpeg
        self.idle_timeout = idle_timeout
        self.preset = preset
        self.sessions: dict[str, StreamSession] = {}
        self._lock = asyncio.Lock()
        self._reaper: asyncio.Task | None = None

    # ── lifecycle ─────────────────────────────────────────────────────────────

    def start_reaper(self) -> None:
        shutil.rmtree(self.hls_root, ignore_errors=True)
        self.hls_root.mkdir(parents=True, exist_ok=True)
        if self._reaper is None:
            self._reaper = asyncio.create_task(self._reap_loop())

    async def shutdown(self) -> None:
        if self._reaper:
            self._reaper.cancel()
            self._reaper = None
        for sid in list(self.sessions):
            await self.stop(sid)

    async def _reap_loop(self) -> None:
        while True:
            await asyncio.sleep(5)
            try:
                await self.reap_idle()
            except Exception:  # never let the reaper die
                logger.exception("Stream reaper error")

    async def reap_idle(self) -> list[str]:
        now = time.monotonic()
        stale = [s.id for s in self.sessions.values() if now - s.last_access > self.idle_timeout]
        for sid in stale:
            logger.info("Reaping idle stream %s", sid)
            await self.stop(sid)
        return stale

    # ── public API ────────────────────────────────────────────────────────────

    def active_count(self) -> int:
        return sum(1 for s in self.sessions.values() if s.running or s.error is None)

    async def start(
        self,
        *,
        username: str,
        channel: str,
        channel_name: str,
        source_url: str,
        quality: str,
        limit: int,
    ) -> StreamSession:
        async with self._lock:
            # Failed sessions don't hold a tuner — clean them up first.
            for s in [s for s in self.sessions.values() if s.error is not None]:
                await self._stop_locked(s.id)
            if self.active_count() >= limit:
                raise StreamLimitError(f"Stream limit reached ({limit}). Close a stream to start another.")

            sid = uuid.uuid4().hex
            out_dir = self.hls_root / sid
            out_dir.mkdir(parents=True, exist_ok=True)
            session = StreamSession(
                id=sid,
                username=username,
                channel=channel,
                channel_name=channel_name,
                quality=quality if quality in QUALITY_PROFILES else "medium",
                source_url=source_url,
                out_dir=out_dir,
            )
            cmd = build_ffmpeg_cmd(self.ffmpeg, source_url, out_dir, session.quality, self.preset)
            try:
                session.proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdin=asyncio.subprocess.DEVNULL,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.PIPE,
                )
            except FileNotFoundError as exc:
                shutil.rmtree(out_dir, ignore_errors=True)
                raise RuntimeError("ffmpeg is not installed") from exc
            session._tasks.append(asyncio.create_task(self._watch(session)))
            self.sessions[sid] = session
            logger.info("Started stream %s: %s ch %s (%s)", sid, username, channel, session.quality)
            return session

    async def stop(self, sid: str) -> bool:
        async with self._lock:
            return await self._stop_locked(sid)

    def get(self, sid: str) -> StreamSession | None:
        return self.sessions.get(sid)

    async def wait_for_playlist(self, session: StreamSession, timeout: float = 20.0) -> bool:
        """Wait until ffmpeg has written the first playlist (or failed)."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if session.playlist_path.exists():
                return True
            if session.error is not None:
                return False
            session.touch()
            await asyncio.sleep(0.25)
        return session.playlist_path.exists()

    # ── internals ─────────────────────────────────────────────────────────────

    async def _watch(self, session: StreamSession) -> None:
        proc = session.proc
        assert proc is not None and proc.stderr is not None
        while True:
            line = await proc.stderr.readline()
            if not line:
                break
            text = line.decode(errors="replace").strip()
            if text:
                session.stderr_tail.append(text)
                logger.debug("ffmpeg[%s]: %s", session.id[:8], text)
        rc = await proc.wait()
        if session.id in self.sessions and rc not in (0, -15, 255):
            session.error = explain_ffmpeg_error(list(session.stderr_tail), rc)
            logger.warning("Stream %s ended: %s", session.id, session.error)
        elif session.id in self.sessions and session.error is None:
            session.error = "Stream ended."

    async def _stop_locked(self, sid: str) -> bool:
        session = self.sessions.pop(sid, None)
        if session is None:
            return False
        proc = session.proc
        if proc and proc.returncode is None:
            try:
                proc.terminate()
                await asyncio.wait_for(proc.wait(), timeout=3)
            except (ProcessLookupError, asyncio.TimeoutError):
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
        for t in session._tasks:
            t.cancel()
        shutil.rmtree(session.out_dir, ignore_errors=True)
        logger.info("Stopped stream %s", sid)
        return True


def is_safe_segment_name(name: str) -> bool:
    """Only serve files ffmpeg wrote: seg_00001.ts or index.m3u8."""
    if name == PLAYLIST_NAME:
        return True
    return name.startswith("seg_") and name.endswith(".ts") and name[4:-3].isdigit() and os.sep not in name
