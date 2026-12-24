import asyncio
import logging
import os
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from . import db, recorder
from .config import get_settings
from .scheduling import tz

_WEEK_DAYS = 7
_PETS = ("roll_roll", "peanut")
log = logging.getLogger(__name__)

_task: asyncio.Task | None = None


def highlights_dir() -> Path:
    d = Path(get_settings().highlights_dir)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _candidates(start: datetime, days: int):
    """Read only published filenames. Admin corrections override the feeder."""
    end = start + timedelta(days=days)
    owners = {event["clip"]: set(event["eaters"]) for event in db.get_feed_events(start)
              if event["clip"]}
    root = recorder.recordings_dir()
    candidates = []
    for pet in _PETS:
        folder = recorder.recordings_dir(pet)
        for path in folder.glob("*.mp4"):
            if path.is_symlink() or not path.is_file():
                continue
            try:
                stamp = datetime.strptime(path.stem, recorder.FILENAME_FMT).replace(tzinfo=tz())
            except ValueError:
                continue
            if not start <= stamp < end:
                continue
            name = path.relative_to(root).as_posix()
            eaters = owners.get(name, {pet}).intersection(_PETS)
            if eaters:
                candidates.append((stamp, path, eaters))
    return sorted(candidates, key=lambda item: (item[0], item[1]))


async def _ffmpeg(*args: str) -> int:
    """Return completed video frame count, or zero on a media error."""
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-progress", "pipe:1",
        *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=300)
    except (asyncio.CancelledError, asyncio.TimeoutError) as exc:
        if proc.returncode is None:
            proc.kill()
        await proc.wait()
        if isinstance(exc, asyncio.TimeoutError):
            log.warning("Highlight media operation timed out")
            return 0
        raise
    if proc.returncode or stderr:
        log.warning("Highlight media error: %s", stderr[:300].decode(errors="replace"))
        return 0
    return max((int(line[6:]) for line in stdout.splitlines() if line.startswith(b"frame=")), default=0)


async def _select_clips(start: datetime, stage: Path):
    # Pin inputs before the recorder's rolling seven-day cleanup can remove them.
    pinned = []
    for i, (stamp, source, eaters) in enumerate(_candidates(start, _WEEK_DAYS)):
        path = stage / f"{i}.mp4"
        try:
            os.link(source, path)
        except FileNotFoundError:
            continue
        except OSError:
            # Recordings and highlights can live on different filesystems.
            pinned.append((stamp, source, eaters, path))
            continue
        pinned.append((stamp, path, eaters, path))

    seen = set()
    chosen = []
    for stamp, source, eaters, path in pinned:
        slots = {(stamp.date(), pet) for pet in eaters}
        if slots <= seen:
            continue
        if path != source:
            try:
                await asyncio.to_thread(shutil.copyfile, source, path)
            except FileNotFoundError:
                continue
        # Decode sequentially with a single thread. Bad clips never consume a slot.
        frames = await _ffmpeg("-threads", "1", "-i", str(path), "-map", "0:v:0",
                               "-fps_mode", "passthrough", "-f", "null", "-")
        if frames:
            chosen.append((path, frames))
            seen.update(slots)
        else:
            log.warning("Skipping invalid recording at %s for %s", stamp, sorted(eaters))
    return chosen


async def compile_week(week_start: datetime) -> Path | None:
    """One first valid clip per HK day and eater. Publish complete weeks atomically."""
    if week_start.tzinfo is None:
        week_start = week_start.replace(tzinfo=tz())
    start = week_start.astimezone(tz()).replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=_WEEK_DAYS - 1)
    dest = highlights_dir() / f"highlight_{start:%Y-%m-%d}_to_{end:%Y-%m-%d}.mp4"
    if dest.exists():
        return None
    with TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp)
        clips = await _select_clips(start, stage)
        if not clips:
            return None
        playlist = stage / "list.txt"
        playlist.write_text("".join(f"file '{path.name}'\n" for path, _ in clips))
        output = stage / "weekly.mp4"
        frames = await _ffmpeg("-f", "concat", "-i", str(playlist), "-map", "0",
                               "-c", "copy", "-movflags", "+faststart", str(output))
        if frames != sum(count for _, count in clips) or not output.is_file():
            log.error("Incomplete weekly highlight: %s", dest.name)
            return None
        try:
            os.link(output, dest)
        except FileExistsError:
            return None
        return dest


def _seconds_until_next_sunday_midnight() -> float:
    now = datetime.now(tz())
    days_ahead = (6 - now.weekday()) % 7  # Monday=0 ... Sunday=6
    next_sunday = (now + timedelta(days=days_ahead)).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    if next_sunday <= now:
        next_sunday += timedelta(days=7)
    return (next_sunday - now).total_seconds()


async def _schedule_loop() -> None:
    while True:
        await asyncio.sleep(_seconds_until_next_sunday_midnight())
        run_at = datetime.now(tz())
        week_start = (run_at - timedelta(days=_WEEK_DAYS)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        try:
            await compile_week(week_start)
        except Exception:
            # one bad week (ffmpeg hiccup, disk issue, etc.) must not kill
            # the loop for every week after it
            log.exception("Weekly highlight failed")


def start() -> None:
    global _task
    _task = asyncio.create_task(_schedule_loop())


def stop() -> None:
    if _task:
        _task.cancel()
