import asyncio
import logging
import time
from dataclasses import dataclass

from . import buffer, ha, notify, camera_recovery as camera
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
_monitor: asyncio.Task | None = None
_bg: set[asyncio.Task] = set()
_reload_lock = asyncio.Lock()
_last_petkit_reload: float | None = None
_SHARED_RELOAD_SECONDS = 60


def is_online(pet_id: str = "roll_roll") -> bool:
    return _states[pet_id].online


def _push(text: str) -> None:
    """Fire-and-forget a Telegram alert without blocking the watch loop (and
    without the task getting garbage-collected mid-flight)."""
    _spawn_background(_send_with_retry(text))


async def _send_with_retry(text: str) -> bool:
    """Retry transient Telegram failures without delaying stream checks."""
    s = get_settings()
    if not s.telegram_bot_token or not s.telegram_chat_id:
        return False
    for attempt in range(3):
        if await notify.send(text):
            return True
        if attempt < 2:
            await asyncio.sleep((3, 10)[attempt])
    log.warning("stream alert not delivered after 3 Telegram attempts")
    return False


def _spawn_background(coro) -> None:
    """Keep slow notification and repair I/O off the other camera's tick."""
    t = asyncio.create_task(coro)
    _bg.add(t)
    t.add_done_callback(_bg.discard)


def _restart_go2rtc(pet_id: str) -> bool:
    """Ask the matching root-run path unit to restart one camera's go2rtc."""
    from pathlib import Path
    s = get_settings()
    trigger = (s.go2rtc_restart_trigger if pet_id == "roll_roll"
               else s.go2rtc_peanut_restart_trigger)
    try:
        Path(trigger).touch()
        return True
    except OSError as exc:
        log.warning("could not touch %s go2rtc restart trigger: %s", pet_id, exc)
        return False


async def _recover(pet_id: str) -> None:
    """Refresh the shared HA session, then restart only this camera's bridge."""
    global _last_petkit_reload
    from . import privacy
    outage = _states[pet_id].down_since
    stamp = privacy.changed(pet_id)
    async with _reload_lock:
        elapsed_at = time.monotonic()
        if (_last_petkit_reload is None or
                elapsed_at - _last_petkit_reload >= _SHARED_RELOAD_SECONDS):
            log.info("%s stream down — auto-recovery: reload PetKit integration", pet_id)
            try:
                await ha.reload_petkit(pet_id)
            except ha.HAError as exc:
                log.warning("PetKit reload failed for %s: %s", pet_id, exc)
            else:
                _last_petkit_reload = time.monotonic()
    await asyncio.sleep(25)
    if privacy.blocked(pet_id) or buffer.stream_online(pet_id):
        log.info("%s stream recovered after PetKit reload; bridge restart skipped", pet_id)
        return
    ok = _restart_go2rtc(pet_id)
    log.info("%s auto-recovery go2rtc restart requested ok=%s", pet_id, ok)

    if (ok and pet_id == camera.PET and outage is not None
            and get_settings().downstairs_camera_recovery):
        await asyncio.sleep(camera.BRIDGE_GRACE)
        async with _reload_lock:
            await camera.cycle(lambda: _states[pet_id].down_since == outage
                               and privacy.changed(pet_id) == stamp)


async def _monitor_camera():
    """Run independently of both stream checks, including after service restart."""
    from . import privacy
    stable_since = None
    last_retry = None
    while True:
        try:
            record = camera.load()
            if record.get("locked"):
                private = privacy.blocked(camera.PET)
                online = not private and buffer.stream_online(camera.PET)
                tick = time.monotonic()
                if record.get("restore_pending"):
                    stable_since = None
                    if (not private and not _reload_lock.locked()
                            and (last_retry is None or tick - last_retry >= 60)):
                        async with _reload_lock:
                            last_retry = tick
                            await camera.restore(record)
                else:
                    camera.observe(record, online)
                    if not online:
                        stable_since = None
                    elif stable_since is None:
                        stable_since = tick
                    elif tick - stable_since >= 300:
                        record["locked"] = False
                        camera._save(record, record["step"])
                        stable_since = None
        except Exception:
            log.exception("roll_roll stage3 monitor failed")
        await asyncio.sleep(_CHECK_SECONDS)


async def _check_one(pet_id: str) -> None:
    from . import privacy
    if privacy.blocked(pet_id):
        return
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
        if s.stream_auto_recover:
            location = "樓下" if pet_id == "roll_roll" else "樓上"
            details.append(f"🛠️ 將嘗試重新載入 PetKit 並重啟{location}串流。")
        _push(notify.format_owner_message(
            "🔴 直播中斷", hong_kong_now(), pet_id, details,
        ))
    # Leave the full observation window free of another downstairs repair.
    if (pet_id == camera.PET and getattr(s, "downstairs_camera_recovery", False)
            and camera.load().get("step") == "monitoring"):
        return
    if (s.stream_auto_recover
            and down_for >= s.stream_recover_after_seconds
            and (state.last_recover is None or
                 elapsed_at - state.last_recover >= s.stream_recover_cooldown_seconds)):
        state.last_recover = elapsed_at
        _spawn_background(_recover(pet_id))


async def _loop() -> None:
    while True:
        for pet_id in ("roll_roll", "peanut"):
            try:
                await _check_one(pet_id)
            except Exception:
                log.exception("stream watch failed for %s", pet_id)
        await asyncio.sleep(_CHECK_SECONDS)


def start() -> None:
    global _task, _monitor
    _task = asyncio.create_task(_loop())
    enabled = get_settings().downstairs_camera_recovery
    log.info("roll_roll stage3 enabled=%s, grace=%ss observe=%ss", enabled,
             camera.BRIDGE_GRACE, camera.OBSERVE)
    if enabled or camera.load().get("locked"):
        _monitor = asyncio.create_task(_monitor_camera())


def stop() -> None:
    if _task:
        _task.cancel()
    if _monitor:
        _monitor.cancel()
