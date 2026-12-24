from . import privacy
import asyncio
import os
from datetime import datetime, timedelta
from pathlib import Path

from .config import get_settings
from .scheduling import tz

FILENAME_FMT = "%Y-%m-%d_%H%M%S"

_run_tasks: dict[str, asyncio.Task] = {}
_cleanup_task: asyncio.Task | None = None
_procs: dict[str, asyncio.subprocess.Process] = {}


def buffer_dir(pet_id: str = "roll_roll") -> Path:
    d = Path(get_settings().buffer_dir)
    if pet_id == "peanut":
        d = d / "peanut"
    d.mkdir(parents=True, exist_ok=True)
    return d


def segments_covering(start: datetime, end: datetime,
                      pet_id: str = "roll_roll") -> list[Path]:
    seg_seconds = get_settings().buffer_segment_seconds
    items: list[tuple[datetime, Path]] = []
    for f in buffer_dir(pet_id).glob("*.mp4"):
        try:
            stamp = datetime.strptime(f.stem, FILENAME_FMT).replace(tzinfo=tz())
        except ValueError:
            continue
        # a segment roughly covers [stamp, stamp + seg_seconds) — keep it if
        # that window overlaps the requested [start, end] at all
        if stamp + timedelta(seconds=seg_seconds) >= start and stamp <= end:
            items.append((stamp, f))
    items.sort(key=lambda x: x[0])
    return [p for _, p in items]


def newest_segment_age(pet_id: str = "roll_roll") -> float | None:
    """Seconds since the most recent *data-bearing* buffer segment was last
    written, or None if there are none yet. The 24/7 recorder writes a fresh
    segment every few seconds while frames flow; a frozen mtime means the
    upstream stream has stalled.

    Only segments above a byte floor count: when go2rtc is up but starved of
    frames (a real PetKit cloud stall), the recorder's ffmpeg keeps
    reconnecting and can churn out near-empty segments with fresh mtimes —
    counting those would falsely read as 'online'. A real 5s segment is
    hundreds of KB; the floor rejects the empty churn and the just-opened
    current segment, so age reflects the last segment that actually carried
    video."""
    floor = get_settings().buffer_min_segment_bytes
    newest: float | None = None
    for f in buffer_dir(pet_id).glob("*.mp4"):
        try:
            stat = f.stat()
        except OSError:
            continue
        if stat.st_size < floor:
            continue
        if newest is None or stat.st_mtime > newest:
            newest = stat.st_mtime
    if newest is None:
        return None
    return max(0.0, datetime.now(tz()).timestamp() - newest)


def stream_online(pet_id: str = "roll_roll") -> bool:
    """True when the live stream is actually delivering frames, judged by
    buffer-segment freshness rather than HA reachability (HA keeps reporting
    'streaming' through a PetKit cloud stall)."""
    age = newest_segment_age(pet_id)
    if age is None:
        return False
    return age <= get_settings().stream_stale_seconds


def _cleanup_old() -> None:
    cutoff = datetime.now(tz()) - timedelta(seconds=get_settings().buffer_window_seconds)
    for pet_id in ("roll_roll", "peanut"):
        for f in buffer_dir(pet_id).glob("*.mp4"):
            try:
                stamp = datetime.strptime(f.stem, FILENAME_FMT).replace(tzinfo=tz())
            except ValueError:
                continue
            if stamp < cutoff:
                f.unlink(missing_ok=True)


async def pause(pet_id):
    proc = _procs.get(pet_id)
    if proc and proc.returncode is None:
        try:
            proc.kill()
        except ProcessLookupError:
            pass
        await proc.wait()


async def _run_loop(pet_id: str) -> None:
    s = get_settings()
    stream = "peanut_h264" if pet_id == "peanut" else "petkit_h264"
    rtsp_port = 8555 if pet_id == "peanut" else 8554
    out_pattern = str(buffer_dir(pet_id) / "%Y-%m-%d_%H%M%S.mp4")
    # ffmpeg's -strftime filenames use the process's wall clock. catcam.service
    # doesn't set TZ (unlike go2rtc.service), so without this the CT's default
    # UTC clock gets written into filenames that recorder.py/segments_covering
    # then interpret as HK time — files look ~8h "old" the instant they're
    # created and _cleanup_old() deletes them within one cleanup cycle.
    env = {**os.environ, "TZ": "Asia/Hong_Kong"}
    while True:
        if privacy.blocked(pet_id):
            await asyncio.sleep(1)
            continue
        _procs[pet_id] = await asyncio.create_subprocess_exec(
            "ffmpeg", "-hide_banner", "-v", "error",
            "-rtsp_transport", "tcp",
            "-i", f"rtsp://127.0.0.1:{rtsp_port}/{stream}",
            "-c", "copy",
            "-f", "segment", "-segment_time", str(s.buffer_segment_seconds),
            "-reset_timestamps", "1", "-strftime", "1",
            out_pattern,
            env=env,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        if privacy.blocked(pet_id):
            await pause(pet_id)
        await _procs[pet_id].wait()
        # ffmpeg died (go2rtc restart, brief network hiccup) — respawn after
        # a short backoff rather than leaving the buffer silently empty
        await asyncio.sleep(3)


async def _cleanup_loop() -> None:
    while True:
        try:
            _cleanup_old()
        except Exception:
            pass
        await asyncio.sleep(get_settings().buffer_segment_seconds)


def start() -> None:
    global _cleanup_task
    for pet_id in ("roll_roll", "peanut"):
        _run_tasks[pet_id] = asyncio.create_task(_run_loop(pet_id))
    _cleanup_task = asyncio.create_task(_cleanup_loop())


def stop() -> None:
    for task in _run_tasks.values():
        task.cancel()
    if _cleanup_task:
        _cleanup_task.cancel()
    for proc in _procs.values():
        if proc.returncode is None:
            try:
                proc.terminate()
            except ProcessLookupError:
                # ffmpeg may exit between the returncode check and terminate.
                pass
