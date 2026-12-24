"""Single-worker camera gate. Only the fixed MSE feeds may leave CatCam."""
import asyncio
import json
import time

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


def load():
    global _state
    _state = json.loads(db._get_state(KEY, '{"revision":0,"closed":[],"changed":{}}'))
    if not isinstance(_state["closed"], list) or not set(_state["closed"]) <= _sessions.keys():
        raise ValueError("Invalid camera privacy state")


def blocked(key):
    return key in _state["closed"] or (key == "sidecam" and "peanut" in _state["closed"])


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
    global _state
    from . import buffer
    targets = list(_sessions) if key == "all" else [key]
    closed = set(_state["closed"])
    stamps = dict(_state["changed"])
    for target in targets:
        if close != (target in closed):
            (closed.add if close else closed.discard)(target)
            stamps[target] = time.time()
    new = dict(revision=_state["revision"] + 1, closed=sorted(closed), changed=stamps)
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
