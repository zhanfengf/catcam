"""Downstairs only. Keep a durable restore intent before touching the camera."""
import asyncio
import json
import logging
import time

import httpx

from . import buffer, db, privacy
from .config import get_settings
from .scheduling import now

log = logging.getLogger("catcam.streamwatch")
PET = "roll_roll"
ENTITY = "switch.zhi_ma_guan_jia_camera"
KEY = "camera_recovery_roll_roll_v1"
BRIDGE_GRACE = 90
OBSERVE = 180
MIN_GAP = 3600


def _save(record, step):
    record["step"] = step
    record["updated_at"] = now().isoformat()
    db._set_state(KEY, json.dumps(record))
    log.info("roll_roll stage3 %s", json.dumps(record))


def load():
    return json.loads(db._get_state(KEY, "{}"))


async def _switch(action=None):
    s = get_settings()
    if s.preview_mode or not s.ha_token:
        return "unknown"
    try:
        async with httpx.AsyncClient(timeout=5, headers={
            "Authorization": f"Bearer {s.ha_token}"}) as client:
            base = s.ha_url.rstrip("/") + "/api/"
            if action is None:
                resp = await client.get(base + "states/" + ENTITY)
                resp.raise_for_status()
                return resp.json()["state"]
            resp = await client.post(base + "services/switch/turn_" + action,
                                     json={"entity_id": ENTITY})
            resp.raise_for_status()
            return "accepted"
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        log.warning("roll_roll stage3 HA %s failed: %s", action, type(exc).__name__)
        return "unknown"


async def restore(record):
    # Never repeat OFF on a timeout. Only retry restoring the previous ON state.
    for attempt in range(3):
        if privacy.blocked(PET):
            return False
        await _switch("on")
        await asyncio.sleep(2)
        if await _switch() == "on":
            record.update(restore_pending=False, on_at=now().isoformat(),
                          watch_start=time.time())
            _save(record, "monitoring")
            return True
        if attempt < 2:
            await asyncio.sleep(3)
    _save(record, "restore_unconfirmed")
    return False


async def cycle(still_down):
    s = get_settings()
    if s.preview_mode or not s.stream_auto_recover or not s.downstairs_camera_recovery:
        return
    old = load()
    if old.get("locked") or time.time() - old.get("started", 0) < MIN_GAP:
        return
    stamp = privacy.changed(PET)
    if privacy.blocked(PET) or buffer.stream_online(PET) or not still_down():
        return
    if await _switch() != "on":
        log.info("roll_roll stage3 skipped: camera not confirmed on")
        return
    if (privacy.blocked(PET) or privacy.changed(PET) != stamp
            or buffer.stream_online(PET) or not still_down()):
        return
    record = dict(started=time.time(), started_at=now().isoformat(),
                  locked=True, restore_pending=True, privacy_stamp=stamp)
    _save(record, "off_requested")
    try:
        record["off_request"] = await _switch("off")
        deadline = time.monotonic() + 15
        await asyncio.sleep(2)
        record["off_confirmed"] = await _switch() == "off"
        _save(record, "off_checked")
        await asyncio.sleep(max(0, deadline - time.monotonic()))
    finally:
        await restore(record)


def observe(record, online):
    if record.get("step") != "monitoring":
        return
    elapsed = int(time.time() - record["watch_start"])
    if privacy.blocked(PET) or privacy.changed(PET) != record["privacy_stamp"]:
        _save(record, "privacy_interrupted")
        return
    if online and "first_video_seconds" not in record:
        record.update(first_video_seconds=elapsed, first_video_at=now().isoformat())
        _save(record, "monitoring")
    if elapsed >= OBSERVE:
        record["observed_seconds"] = elapsed
        _save(record, "video_online" if online else "video_offline")
