import asyncio
import logging
import time
from dataclasses import dataclass

from . import buffer, ha, notify
from .config import get_settings
from .scheduling import now as hong_kong_now

log = logging.getLogger("catcam.streamwatch")

_CHECK_SECONDS = 15

@dataclass
class WatchState:
    online: bool = True
    down_since: float | None = None
    last_recover: float | None = None
    notified_down: bool = False


_states = {pet_id: WatchState() for pet_id in ("roll_roll", "peanut")}
_task: asyncio.Task | None = None
_bg: set[asyncio.Task] = set()


def is_online(pet_id: str = "roll_roll") -> bool:
    return _states[pet_id].online


def _push(text: str) -> None:
    """Fire-and-forget a Telegram alert without blocking the watch loop (and
    without the task getting garbage-collected mid-flight)."""
    _spawn_background(notify.send(text))


def _spawn_background(coro) -> None:
    """Keep slow notification and repair I/O off the other camera's tick."""
    t = asyncio.create_task(coro)
    _bg.add(t)
    t.add_done_callback(_bg.discard)


def _restart_go2rtc() -> bool:
    """Request a go2rtc restart without any root privilege: touch a trigger
    file the catcam user owns. A root-run systemd path unit
    (go2rtc-restart.path → go2rtc-restart.service, in deploy/) watches it and
    runs `systemctl restart go2rtc` on modification. This CT has no sudo, and
    this keeps catcam's extra capability to exactly one action."""
    from pathlib import Path
    try:
        Path(get_settings().go2rtc_restart_trigger).touch()
        return True
    except OSError as exc:
        log.warning("could not touch go2rtc restart trigger: %s", exc)
        return False


async def _recover() -> None:
    """Same sequence as scripts/fix-catcam-stream.sh, run in-process: reload the
    PetKit integration (the real fix), then restart go2rtc so it re-pulls a
    fresh WHEP session."""
    log.info("stream down — auto-recovery: reload PetKit integration")
    try:
        await ha.reload_petkit()
    except ha.HAError as exc:
        log.warning("PetKit reload failed: %s", exc)
    await asyncio.sleep(25)
    ok = _restart_go2rtc()
    log.info("auto-recovery go2rtc restart requested ok=%s", ok)


async def _check_one(pet_id: str) -> None:
    state = _states[pet_id]
    state.online = buffer.stream_online(pet_id)
    s = get_settings()
    elapsed_at = time.monotonic()
    if state.online:
        if state.down_since is not None and state.notified_down:
            down_s = int(elapsed_at - state.down_since)
            _push(notify.format_owner_message(
                "🟢 直播恢復", hong_kong_now(), pet_id,
                [f"⏱️ 中斷時間：約 {down_s} 秒", "📌 直播畫面已恢復。"],
            ))
        state.down_since = None
        state.notified_down = False
        return

    if state.down_since is None:
        state.down_since = elapsed_at
    down_for = elapsed_at - state.down_since
    # Each camera gets one alert per sustained outage, then one recovery alert.
    if down_for >= s.stream_recover_after_seconds and not state.notified_down:
        state.notified_down = True
        details = [f"⏱️ 已中斷：約 {int(down_for)} 秒"]
        if pet_id == "roll_roll" and s.stream_auto_recover:
            details.append("🛠️ 將嘗試重新載入 PetKit 並重啟樓下串流。")
        _push(notify.format_owner_message(
            "🔴 直播中斷", hong_kong_now(), pet_id, details,
        ))
    # Only the established downstairs repair path is enabled. Upstairs has
    # its own go2rtc service and must not touch the downstairs restart trigger.
    if (pet_id == "roll_roll" and s.stream_auto_recover
            and down_for >= s.stream_recover_after_seconds
            and (state.last_recover is None or
                 elapsed_at - state.last_recover >= s.stream_recover_cooldown_seconds)):
        state.last_recover = elapsed_at
        _spawn_background(_recover())


async def _loop() -> None:
    while True:
        for pet_id in ("roll_roll", "peanut"):
            try:
                await _check_one(pet_id)
            except Exception:
                log.exception("stream watch failed for %s", pet_id)
        await asyncio.sleep(_CHECK_SECONDS)


def start() -> None:
    global _task
    _task = asyncio.create_task(_loop())


def stop() -> None:
    if _task:
        _task.cancel()
