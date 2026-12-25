import asyncio
import logging
from datetime import datetime, timedelta
from pathlib import Path

import httpx

from . import buffer, db, notify, privacy
from tempfile import TemporaryDirectory
from .config import get_settings
from .scheduling import tz

logger = logging.getLogger(__name__)

# same counter driving /admin/history — watching it here too means every
# real dispense gets a clip, regardless of trigger (site, app, physical
# button, scheduled auto-feed), not just the ones this backend itself
# triggers via /feed or /admin/feed
_FEED_COUNT_ENTITY = "sensor.zhi_ma_guan_jia_times_dispensed"
_POLL_SECONDS = 10

FILENAME_FMT = "%Y-%m-%d_%H%M%S"

_tasks: dict[str, asyncio.Task] = {}
# Capture jobs are local to this worker and never survive a restart.
_capturing: dict[tuple[str, str], float] = {}


def clip_pending(pet_id: str, fed_at: str) -> bool:
    stamp = _capturing.get((pet_id, fed_at))
    return stamp is not None and not privacy.blocked(pet_id) and privacy.changed(pet_id) == stamp


def recordings_dir(pet_id: str = "roll_roll") -> Path:
    d = Path(get_settings().recordings_dir)
    if pet_id == "peanut":
        d = d / "peanut"
    d.mkdir(parents=True, exist_ok=True)
    return d


async def _get_times_dispensed(client: httpx.AsyncClient,
                               pet_id: str = "roll_roll") -> int | None:
    s = get_settings()
    entity = s.peanut_feed_counter_entity if pet_id == "peanut" else _FEED_COUNT_ENTITY
    url = f"{s.ha_url.rstrip('/')}/api/states/{entity}"
    headers = {"Authorization": f"Bearer {s.ha_token}"}
    try:
        resp = await client.get(url, headers=headers, timeout=10.0)
    except httpx.RequestError:
        return None
    if resp.status_code >= 400:
        return None
    try:
        return int(resp.json()["state"])
    except (KeyError, ValueError, TypeError):
        return None


async def _notify_visitor_feed(when: datetime, visitor: dict, clip_name: str | None,
                               pet_id: str = "roll_roll") -> None:
    s = get_settings()
    ip = visitor.get("ip") or "?"
    country = visitor.get("country") or "?"
    clip_url = f"{s.public_base_url.rstrip('/')}/clips/{clip_name}" if clip_name else None
    await notify.send(notify.format_owner_message(
        "🍚 訪客出糧", when, pet_id,
        [f"🌐 訪客：{ip} · {country}"], clip_url, recording=True,
    ))


async def _notify_auto_feed(when: datetime, clip_name: str | None,
                            pet_id: str = "roll_roll", window: str | None = None) -> None:
    """Notify the owner about a CatCam scheduler feed, without IP metadata."""
    s = get_settings()
    details = [f"📅 自動時段：{window}"] if window else []
    if pet_id == "peanut":
        details.append(f"🍚 出糧：1 號糧倉，{s.peanut_feed_portions} 份")
    else:
        details.append(f"🍚 出糧：{s.feed_amount}g")
    clip_url = f"{s.public_base_url.rstrip('/')}/clips/{clip_name}" if clip_name else None
    await notify.send(notify.format_owner_message(
        "🤖 自動出糧", when, pet_id, details, clip_url, recording=True,
    ))


async def _record_clip(
    when: datetime,
    visitor: dict | None = None,
    source: str = "visitor",
    pet_id: str = "roll_roll",
    auto_window: str | None = None,
) -> None:
    s = get_settings()
    final_path = recordings_dir(pet_id) / (when.strftime(FILENAME_FMT) + ".mp4")

    stamp = privacy.changed(pet_id)
    # Never publish a pre-roll overlapping the private interval, even after restart.
    if not privacy.blocked(pet_id) and when.timestamp() - s.pre_roll_seconds > stamp:
        with TemporaryDirectory(dir=final_path.parent) as stage:
            candidate = Path(stage) / final_path.name
            key = (pet_id, when.isoformat())
            _capturing[key] = stamp
            try:
                await _capture(when, pet_id, candidate, s, stamp)
            finally:
                _capturing.pop(key, None)
            if candidate.exists() and not privacy.blocked(pet_id) and privacy.changed(pet_id) == stamp:
                candidate.replace(final_path)

    clip_name: str | None = None
    if final_path.exists():
        # phase 2 of the activity feed — attach the finished clip to the "fed"
        # event already logged at detection time in _poll_loop
        clip_name = f"peanut/{final_path.name}" if pet_id == "peanut" else final_path.name
        db.set_feed_event_clip(when, clip_name, datetime.now(tz()), pet_id)
        _cleanup_old()
    else:
        logger.warning("recorder: no clip produced for trigger at %s", when)

    # Telegram alerts are sent after recording so every successful message
    # carries a ready-to-play clip. Visitor alerts include IP/country; an
    # auto-feed alert deliberately has no IP because no visitor triggered it.
    if visitor and get_settings().notify_visitor_feeds:
        await _notify_visitor_feed(when, visitor, clip_name, pet_id)
    elif source == "auto" and get_settings().notify_auto_feeds:
        await _notify_auto_feed(when, clip_name, pet_id, auto_window)


async def _capture(when, pet_id, final_path, s, stamp):
    # wait for the 24/7 ring buffer to actually have footage past `when` —
    # the pre-roll segments covering before `when` already exist by now,
    # it's the post-roll ones we have to wait for
    await asyncio.sleep(s.post_roll_seconds)

    if privacy.blocked(pet_id) or privacy.changed(pet_id) != stamp:
        return
    splice_start = when - timedelta(seconds=s.pre_roll_seconds)
    splice_end = when + timedelta(seconds=s.post_roll_seconds)
    segments = buffer.segments_covering(splice_start, splice_end, pet_id)

    if not segments:
        # buffer empty/not running (e.g. just after a restart, before the
        # first segment lands) — fall back to a plain post-trigger export
        # so a feed event never silently produces nothing, just without
        # the pre-roll
        logger.warning("recorder: no buffer segments covering %s, falling back to live export", when)
        await _record_clip_live_export(final_path, s.recording_seconds, pet_id)
    else:
        # segments are whole 5s chunks, so concatenating them raw would
        # start the clip at the start of whichever segment happens to
        # overlap splice_start — not necessarily `pre_roll_seconds` before
        # `when`. Concat first, then trim the concatenated stream to the
        # exact [splice_start, splice_end] window. -c copy can only cut on
        # a keyframe, not an arbitrary frame, but at this encode's GOP
        # size (50 @ ~27.5fps) that's ~1.8s accuracy — far tighter than
        # the 5s segment boundary, with no re-encode cost.
        first_stamp = datetime.strptime(segments[0].stem, buffer.FILENAME_FMT).replace(tzinfo=tz())
        offset = max(0.0, (splice_start - first_stamp).total_seconds())
        duration = s.pre_roll_seconds + s.post_roll_seconds

        list_path = final_path.parent / f".{final_path.name}.txt"
        concat_raw = final_path.parent / f".{final_path.name}.raw.mp4"
        list_path.write_text("".join(f"file '{p.resolve()}'\n" for p in segments))
        try:
            proc = await asyncio.create_subprocess_exec(
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_path),
                "-c", "copy", str(concat_raw),
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await proc.wait()
            if concat_raw.exists():
                proc = await asyncio.create_subprocess_exec(
                    "ffmpeg", "-y", "-ss", str(offset), "-i", str(concat_raw),
                    "-t", str(duration), "-c", "copy", "-movflags", "+faststart",
                    str(final_path),
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                await proc.wait()
        finally:
            list_path.unlink(missing_ok=True)
            concat_raw.unlink(missing_ok=True)

async def _record_clip_live_export(final_path: Path, seconds: int,
                                   pet_id: str = "roll_roll") -> None:
    stamp = privacy.changed(pet_id)
    raw_path = final_path.with_suffix(".part")
    stream = "peanut_h264" if pet_id == "peanut" else "petkit_h264"
    api_port = 1985 if pet_id == "peanut" else 1984
    url = f"http://127.0.0.1:{api_port}/api/stream.mp4?src={stream}&duration={seconds}"
    timeout = httpx.Timeout(10.0, read=seconds + 15)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            async with client.stream("GET", url) as resp:
                if resp.status_code >= 400:
                    logger.warning("recorder: live export got HTTP %s from %s", resp.status_code, stream)
                    return
                with open(raw_path, "wb") as f:
                    async for chunk in resp.aiter_bytes():
                        if privacy.blocked(pet_id) or privacy.changed(pet_id) != stamp:
                            return
                        f.write(chunk)
    except httpx.RequestError as e:
        logger.warning("recorder: live export request to %s failed: %s", stream, e)
        raw_path.unlink(missing_ok=True)
        return

    # go2rtc's export is fragmented MP4 (the same format it streams over
    # MSE) — a plain <video src> tag can fail to ever load it (confirmed:
    # readyState stuck at 0, no error, just never starts). Remux (lossless,
    # ~0.4s for a 60s clip) into a standard faststart MP4 for the recorder
    # to actually be watchable.
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-y", "-i", str(raw_path), "-c", "copy", "-movflags", "+faststart",
        str(final_path),
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    await proc.wait()
    raw_path.unlink(missing_ok=True)


def _cleanup_old() -> None:
    cutoff = datetime.now(tz()) - timedelta(days=get_settings().recording_retention_days)
    db.prune_feed_events(cutoff)
    for pet_id in ("roll_roll", "peanut"):
        for f in recordings_dir(pet_id).glob("*.mp4"):
            try:
                stamp = datetime.strptime(f.stem, FILENAME_FMT).replace(tzinfo=tz())
            except ValueError:
                continue
            if stamp < cutoff:
                f.unlink(missing_ok=True)

    # orphaned downloads from a crash mid-recording — anything older than
    # one poll+remux cycle is definitely stale, not an in-progress one
    part_cutoff = datetime.now(tz()) - timedelta(minutes=10)
    for pet_id in ("roll_roll", "peanut"):
        for f in recordings_dir(pet_id).glob("*.part"):
            if datetime.fromtimestamp(f.stat().st_mtime, tz()) < part_cutoff:
                f.unlink(missing_ok=True)


def list_recordings(pet_id: str = "roll_roll") -> list[dict]:
    items = []
    for f in recordings_dir(pet_id).glob("*.mp4"):
        try:
            stamp = datetime.strptime(f.stem, FILENAME_FMT).replace(tzinfo=tz())
        except ValueError:
            continue
        filename = f"peanut/{f.name}" if pet_id == "peanut" else f.name
        items.append({"filename": filename, "recorded_at": stamp.isoformat(),
                      "pet_id": pet_id})
    items.sort(key=lambda x: x["recorded_at"], reverse=True)
    return items


def _resolve_feed_source(when: datetime, pet_id: str = "roll_roll") -> tuple[str, str | None, dict | None]:
    """Consume pending trigger metadata for one detected PetKit dispense.

    Auto-feed wins first because it carries a window note; an owner force-feed
    is next; a genuine site visitor carries notification metadata. Anything
    else keeps the historical ``visitor`` fallback used for PetKit app and
    physical-button dispenses.
    """
    auto_window = db.pop_auto_feed_pending(when, 90, pet_id)
    if auto_window:
        return "auto", auto_window, None
    if db.pop_admin_feed_pending(when, 90, pet_id):
        return "admin", None, None
    if db.pop_admin_test_pending(when, 90, pet_id):
        return "admin_test", None, None
    visitor = db.pop_visitor_feed_pending(when, 90, pet_id)
    if visitor:
        return "visitor", None, visitor
    return "petkit", None, None


def _record_detected_feed(when: datetime, pet_id: str = "roll_roll") -> tuple[str, str | None, dict | None]:
    """Persist one counter-detected dispense and return its trigger metadata."""
    source, note, visitor = _resolve_feed_source(when, pet_id)
    if source == "petkit":
        # App, physical-button and PetKit schedule dispenses are real meals.
        # They do not belong in website feed_log, but they do restart the
        # public cooldown from detection time.
        db.set_last_fed_at(when, pet_id)
    db.add_feed_event(when, source=source, note=note, pet_id=pet_id)
    if source == "petkit":
        from . import wet_reservation
        wet_reservation.complete_or_cancel_for_feed(when, "petkit", pet_id)
    return source, note, visitor


async def _poll_loop(pet_id: str) -> None:
    async with httpx.AsyncClient() as client:
        # baseline on startup — don't treat whatever today's count already
        # is as a brand-new event
        last_val = await _get_times_dispensed(client, pet_id)
        while True:
            await asyncio.sleep(_POLL_SECONDS)
            val = await _get_times_dispensed(client, pet_id)
            if val is None:
                continue
            if last_val is not None and val > last_val:
                when = datetime.now(tz())
                # phase 1 of the activity feed: log "fed" immediately so the
                # site can show it ~1 min before the clip finishes rendering.
                # if the scheduler just dispensed (marker set <90s ago), tag
                # this event as that auto-feed so the feed shows the 🤖 line
                source, note, visitor = _record_detected_feed(when, pet_id)
                asyncio.create_task(_record_clip(when, visitor, source, pet_id, note))
            last_val = val


def start() -> None:
    if not get_settings().ha_token:
        return
    for pet_id in ("roll_roll", "peanut"):
        _tasks[pet_id] = asyncio.create_task(_poll_loop(pet_id))


def stop() -> None:
    for task in _tasks.values():
        task.cancel()
