"""Single-worker camera gate. Only the fixed MSE feeds may leave CatCam."""
import asyncio
import json
import time
import logging
import re
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
from fastapi import WebSocket, WebSocketDisconnect
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidHandshake

from . import db
from .config import get_settings

CAMERAS = {
    "camera": ("roll_roll", 1984, "petkit_h264"),
    "camera-peanut": ("peanut", 1985, "peanut_h264"),
    "camera-side": ("sidecam", 1986, "sidecam"),
}
KEY = "camera_privacy_v1"
_state = {"revision": 0, "closed": [], "changed": {}}
_sessions = {key: set() for key, _, _ in CAMERAS.values()}


HK = ZoneInfo("Asia/Hong_Kong")
_CLOCK = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")


def validate_schedule(rows):
    if not isinstance(rows, list):
        raise ValueError("Expected a list")
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"camera", "days", "start", "end", "enabled"}:
            raise ValueError("Invalid window")
        if row["camera"] not in (*_sessions, "all") or type(row["enabled"]) is not bool:
            raise ValueError("Invalid camera or switch")
        days = row["days"]
        if not isinstance(days, list) or not days or any(type(d) is not int or not 0 <= d <= 6 for d in days):
            raise ValueError("Invalid weekdays")
        if len(set(days)) != len(days) or row["start"] == row["end"] or not all(
                isinstance(row[k], str) and _CLOCK.fullmatch(row[k]) for k in ("start", "end")):
            raise ValueError("Invalid time range")
    return rows


def active_cameras(rows, at):
    local = at.astimezone(HK)
    day, clock = local.weekday(), local.strftime("%H:%M")
    active = set()
    for row in rows:
        if not row["enabled"]:
            continue
        start, end = row["start"], row["end"]
        # Overnight windows belong to the weekday on which they begin.
        if start < end:
            match = day in row["days"] and start <= clock < end
        else:
            match = ((day in row["days"] and clock >= start) or
                     ((day - 1) % 7 in row["days"] and clock < end))
        if match:
            active.update(_sessions if row["camera"] == "all" else [row["camera"]])
    return sorted(active)


def current_auto():
    rows = _state.get("schedule", [])
    return active_cameras(rows, datetime.now(HK)) if rows else []


def admin_snapshot():
    return {"revision": _state["revision"], "manual": _state["closed"],
            "automatic": _state.get("automatic", []), "schedule": _state.get("schedule", [])}


def load():
    global _state
    _state = json.loads(db._get_state(KEY, '{"revision":0,"closed":[],"changed":{}}'))
    if not isinstance(_state["closed"], list) or not set(_state["closed"]) <= _sessions.keys():
        raise ValueError("Invalid camera privacy state")
    validate_schedule(_state.get("schedule", []))


def _covers(keys, key):
    return key in keys or (key == "sidecam" and "peanut" in keys)


def blocked(key):
    # Close at the boundary even before the timer wakes. Reopen only after
    # reconciliation has stamped the end of privacy for the recorder.
    return any(_covers(keys, key) for keys in
               (_state["closed"], _state.get("automatic", []), current_auto()))


def snapshot():
    return {"revision": _state["revision"], **{key: blocked(key) for key in _sessions}}


async def public_snapshot():
    local = snapshot()
    if not get_settings().preview_mode:
        return local
    # Preview can add restrictions but never override a production closure.
    async with httpx.AsyncClient(timeout=2, trust_env=False) as client:
        response = await client.get("http://127.0.0.1:8080/privacy")
        response.raise_for_status()
        live = response.json()
    local = snapshot()
    local["inherited"] = {key: live[key] for key in _sessions}
    for key in _sessions:
        local[key] = local[key] or live[key]
    local["liveRevision"] = live["revision"]
    return local


def upstream_url(camera, port, source):
    if get_settings().preview_mode:
        # Every frame must traverse the production gate, even if polling fails.
        return f"ws://127.0.0.1:8080/{camera}/ws?src={source}"
    return f"ws://127.0.0.1:{port}/api/ws?src={source}"


def changed(key):
    return _state["changed"].get(key, 0)


async def update(key, close):
    targets = list(_sessions) if key == "all" else [key]
    closed = set(_state["closed"])
    if close:
        closed.update(targets)
    else:
        closed.difference_update(targets)
    await _apply(sorted(closed), _state.get("schedule", []))


async def reconcile():
    if current_auto() != _state.get("automatic", []):
        await _apply(_state["closed"], _state["schedule"])


async def run_schedule(lock):
    while True:
        await asyncio.sleep(0.5)
        try:
            if current_auto() != _state.get("automatic", []):
                async with lock:
                    await reconcile()
        except Exception:
            logging.getLogger(__name__).exception("Privacy transition failed; will retry")
            await asyncio.sleep(1)


async def save_schedule(rows):
    await _apply(_state["closed"], validate_schedule(rows))


async def _apply(manual, rows):
    global _state
    from . import buffer
    automatic = active_cameras(rows, datetime.now(HK))
    previous = _state["closed"] + _state.get("automatic", [])
    stamps = dict(_state["changed"])
    for key in _sessions:
        if _covers(previous, key) != _covers(manual + automatic, key):
            stamps[key] = time.time()
    new = dict(revision=_state["revision"] + 1, closed=manual, changed=stamps,
               schedule=rows, automatic=automatic)
    db._set_state(KEY, json.dumps(new))
    _state = new
    tasks = []
    for camera in _sessions:
        if blocked(camera):
            tasks.extend(_sessions[camera])
    for task in tasks:
        task.cancel()
    await asyncio.gather(*(buffer.pause(k) for k in ("peanut", "roll_roll") if blocked(k)))
    await asyncio.gather(*tasks, return_exceptions=True)


async def relay(socket: WebSocket, camera: str):
    key, port, source = CAMERAS.get(camera, (None, None, None))
    if not key or blocked(key) or socket.query_params.get("src") != source:
        await socket.close()
        return
    if get_settings().preview_mode:
        try:
            if (await public_snapshot())[key]:
                await socket.close()
                return
        except (httpx.HTTPError, ValueError, KeyError):
            await socket.close()
            return
    task = asyncio.current_task()
    _sessions[key].add(task)
    children = []
    try:
        await socket.accept()
        hello = json.loads(await asyncio.wait_for(socket.receive_text(), 12))
        if hello.get("type") != "mse" or not isinstance(hello.get("value"), str):
            return
        async with connect(upstream_url(camera, port, source),
                           compression=None, proxy=None, close_timeout=1, max_size=None) as upstream:
            await upstream.send(json.dumps({"type": "mse", "value": hello["value"][:1024]}))

            async def forward():
                async for packet in upstream:
                    if blocked(key):
                        break
                    if isinstance(packet, bytes):
                        await socket.send_bytes(packet)
                    else:
                        await socket.send_text(packet)

            children = [asyncio.create_task(forward()), asyncio.create_task(socket.receive())]
            await asyncio.wait(children, return_when=asyncio.FIRST_COMPLETED)
    except (WebSocketDisconnect, ConnectionClosed, InvalidHandshake, OSError, ValueError, AttributeError, asyncio.CancelledError):
        pass
    finally:
        for child in children:
            child.cancel()
        await asyncio.gather(*children, return_exceptions=True)
        _sessions[key].discard(task)
        try:
            await socket.close()
        except (RuntimeError, OSError, WebSocketDisconnect):
            pass
