import asyncio
import hashlib
import hmac
import logging
import time as time_module
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import privacy, autofeed, buffer, db, feedwatch, ha, highlights, presence, recorder, streamwatch, wet_reservation
from .config import get_settings
from .logging_utils import install_sensitive_log_filter
from .ratelimit import check_ip
from .scheduling import build_status, day_start, now

# Without this, every module's `log.info(...)` (streamwatch's auto-recovery
# trail, in particular) is silently dropped — Python's root logger defaults
# to WARNING with no handler attached, so journalctl only ever shows uvicorn's
# own access/error lines, never the app's own INFO breadcrumbs.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
install_sensitive_log_filter()

_feed_lock = asyncio.Lock()


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db(get_settings().db_path)
    privacy.load()
    await privacy.reconcile()
    timer = asyncio.create_task(privacy.run_schedule(_feed_lock))
    try:
        async with services(app):
            yield
    finally:
        timer.cancel()
        await asyncio.gather(timer, return_exceptions=True)


@asynccontextmanager
async def services(app: FastAPI):
    s = get_settings()
    if s.preview_mode:
        # Preview only runs the scheduler against its isolated DB. It never
        # starts HA polling, video capture, recovery, highlights or Telegram.
        autofeed.start()
        wet_reservation.start()
        yield
        wet_reservation.stop()
        autofeed.stop()
        return
    buffer.start()
    recorder.start()
    highlights.start()
    ha.start()
    autofeed.start()
    wet_reservation.start()
    feedwatch.start()
    streamwatch.start()
    yield
    streamwatch.stop()
    feedwatch.stop()
    wet_reservation.stop()
    autofeed.stop()
    ha.stop()
    recorder.stop()
    highlights.stop()
    buffer.stop()


app = FastAPI(title="CatCam Feeder API", lifespan=lifespan)

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.cors_list,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["*"],
)


def client_ip(request: Request) -> str:
    header = get_settings().client_ip_header
    return (
        request.headers.get(header)
        or (request.client.host if request.client else "unknown")
    )


def verify_admin_signature(method: str, path: str, timestamp: str, signature: str) -> bool:
    s = get_settings()
    if not s.admin_token or not timestamp or not signature:
        return False
    try:
        ts = int(timestamp)
    except ValueError:
        return False
    if abs(time_module.time() - ts) > s.admin_sig_window_seconds:
        return False
    expected = hmac.new(
        s.admin_token.encode(),
        f"{method}:{path}:{timestamp}".encode(),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


app.websocket("/{camera}/ws")(privacy.relay)


@app.get("/privacy")
async def privacy_status():
    return JSONResponse(await privacy.public_snapshot(), headers={"Cache-Control": "no-store"})


@app.get("/admin/privacy/schedule")
@app.post("/admin/privacy/schedule/{revision}")
async def privacy_schedule(request: Request, revision: int | None = None):
    raw = await request.body() if request.method == "POST" else b""
    signed_path = request.url.path
    if request.method == "POST":
        signed_path += ":" + hashlib.sha256(raw).hexdigest()
    if not verify_admin_signature(request.method, signed_path,
                                  request.headers.get("x-admin-timestamp", ""),
                                  request.headers.get("x-admin-signature", "")):
        return JSONResponse({"reason": "unauthorized"}, status_code=403)
    if request.method == "POST":
        try:
            rows = privacy.validate_schedule(await request.json())
        except ValueError:
            return JSONResponse({"reason": "invalid"}, status_code=422)
        async with _feed_lock:
            if revision != privacy.snapshot()["revision"]:
                return JSONResponse({"reason": "stale"}, status_code=409)
            await privacy.save_schedule(rows)
    return JSONResponse({"ok": True, **privacy.admin_snapshot()}, headers={"Cache-Control": "no-store"})


@app.post("/admin/privacy/{camera}/{action}/{revision}")
async def change_privacy(request: Request, camera: str, action: str, revision: int):
    if not verify_admin_signature("POST", request.url.path,
                                  request.headers.get("x-admin-timestamp", ""),
                                  request.headers.get("x-admin-signature", "")):
        return JSONResponse({"reason": "unauthorized"}, status_code=403)
    if camera not in ("roll_roll", "peanut", "sidecam", "all") or action not in ("close", "open"):
        return JSONResponse({"reason": "invalid"}, status_code=400)
    async with _feed_lock:
        if revision != privacy.snapshot()["revision"]:
            return JSONResponse({"reason": "stale"}, status_code=409)
        await privacy.update(camera, action == "close")
        return {"ok": True, **privacy.snapshot()}


@app.get("/admin/online")
async def admin_online(request: Request):
    if not verify_admin_signature(
        "GET", "/admin/online",
        request.headers.get("x-admin-timestamp", ""),
        request.headers.get("x-admin-signature", ""),
    ):
        return JSONResponse(status_code=403, content={"ok": False, "reason": "unauthorized"})
    return {"ok": True, "count": presence.count(), "window_seconds": presence.WINDOW_SECONDS}


@app.get("/status")
async def status(request: Request):
    presence.touch(request.headers.get("x-catcam-presence", ""))
    s = get_settings()
    last = db.get_last_fed_at()
    body = build_status(last)
    body["fed_today"] = db.count_feeds_today(day_start(now()))
    body["preview_mode"] = s.preview_mode
    body["ha_online"] = True if s.preview_mode else ha.is_online()
    body["stream_online"] = True if s.preview_mode else streamwatch.is_online()
    body["announcement"] = db.get_announcement()
    body["auto_feed_windows"] = db.get_auto_feed_windows()
    fasting = db.get_fasting()
    body["fasting"] = fasting["active"]
    body["fasting_reason"] = fasting["reason"]
    body["cats_away"] = db.cats_away("roll_roll")
    if privacy.blocked("roll_roll"):
        body.update(can_feed=False, reason="privacy")
    elif body["cats_away"]:
        body["can_feed"] = False
        body["reason"] = "cats_away"
    elif fasting["active"]:
        # admin-initiated fast overrides every other reason — it's a
        # deliberate decision, not an outage, so a visitor should see "Roll
        # Roll is on a diet" rather than an unrelated ha_offline/stream_offline
        # message that happens to also be true at the same moment
        body["can_feed"] = False
        body["reason"] = "fasting"
    elif not body["ha_online"]:
        # HA unreachable overrides the time/cooldown-based reason — no point
        # telling a visitor "try again in 5 min" when the feeder itself is
        # down right now
        body["can_feed"] = False
        body["reason"] = "ha_offline"
    elif not body["stream_online"]:
        # feeder itself is fine, but the camera stream has stalled (PetKit
        # cloud WHEP drop). No point letting a public viewer feed when they
        # can't actually see Roll Roll — mirror the ha_offline treatment.
        body["can_feed"] = False
        body["reason"] = "stream_offline"
    return body


@app.post("/feed")
async def feed(request: Request):
    ip = client_ip(request)

    if not check_ip(ip):
        return JSONResponse(
            status_code=429,
            content={"ok": False, "reason": "too_many_requests",
                     "message": "撳得太密啦，唞一唞先"},
        )

    async with _feed_lock:
        if privacy.blocked("roll_roll"):
            return JSONResponse({"ok": False, "reason": "privacy"}, status_code=403)
        if db.cats_away("roll_roll"):
            return JSONResponse(status_code=403, content={"ok": False, "reason": "cats_away"})
        last = db.get_last_fed_at()
        st = build_status(last)
        if db.get_fasting()["active"]:
            return JSONResponse(status_code=403, content={"ok": False, "reason": "fasting"})
        if not st["can_feed"]:
            code = 403 if st["reason"] in ("outside_hours", "wet_food_reserved") else 429
            if st["reason"] == "outside_hours":
                msg = f"而家係休息時間，餵食時段 {st['window']['open']}–{st['window']['close']}"
            elif st["reason"] == "wet_food_reserved":
                msg = "RollRoll等下食罐罐，暫時唔出乾糧"
            else:
                msg = "啱啱先餵咗，要等下次先得"
            return JSONResponse(
                status_code=code,
                content={"ok": False, **st, "message": msg},
            )


        s = get_settings()
        if not s.preview_mode:
            try:
                await ha.dispense(st["amount"])
            except ha.HAError as exc:
                return JSONResponse(
                    status_code=502,
                    content={"ok": False, "reason": "ha_error",
                             "message": "餵食機而家連唔到，遲啲再試",
                             "detail": str(exc)},
                )

        fed_at = now()
        db.record_feed(fed_at, ip, st["amount"])
        if s.preview_mode:
            db.add_feed_event(fed_at, source="visitor", note="preview")
        else:
            # mark this as a genuine web-visitor feed so the recorder can push a
            # Telegram alert with IP + country once the clip is ready. Country is
            # Cloudflare's own geolocation header (no external geo-IP lookup).
            country = request.headers.get("cf-ipcountry")
            db.set_visitor_feed_pending(ip, country, fed_at)

    new_status = build_status(db.get_last_fed_at())
    return {"ok": True, "message": "餵咗喇！🐱", **new_status}


@app.get("/pets/peanut/status")
async def peanut_status(request: Request):
    presence.touch(request.headers.get("x-catcam-presence", ""))
    s = get_settings()
    body = build_status(db.get_last_fed_at("peanut"), "peanut")
    body["fed_today"] = db.count_feeds_today(day_start(now()), "peanut")
    body["preview_mode"] = s.preview_mode
    body["ha_online"] = True if s.preview_mode else ha.is_online() and await ha.peanut_device_online()
    body["stream_online"] = True if s.preview_mode else buffer.stream_online("peanut")
    body["announcement"] = db.get_announcement()
    body["auto_feed_windows"] = db.get_auto_feed_windows("peanut")
    fasting = db.get_fasting("peanut")
    body["fasting"] = fasting["active"]
    body["fasting_reason"] = fasting["reason"]
    body["cats_away"] = db.cats_away("peanut")
    if privacy.blocked("peanut"):
        body.update(can_feed=False, reason="privacy")
    elif body["cats_away"]:
        body["can_feed"] = False
        body["reason"] = "cats_away"
    elif fasting["active"]:
        body["can_feed"] = False
        body["reason"] = "fasting"
    elif not body["ha_online"]:
        body["can_feed"] = False
        body["reason"] = "ha_offline"
    elif not body["stream_online"]:
        body["can_feed"] = False
        body["reason"] = "stream_offline"
    return body


@app.post("/pets/peanut/feed")
async def peanut_feed(request: Request):
    ip = client_ip(request)
    if not check_ip(ip):
        return JSONResponse(status_code=429, content={"ok": False, "reason": "too_many_requests",
                                                      "message": "撳得太密啦，唞一唞先"})
    async with _feed_lock:
        s = get_settings()
        if privacy.blocked("peanut"):
            return JSONResponse({"ok": False, "reason": "privacy"}, status_code=403)
        if db.cats_away("peanut"):
            return JSONResponse(status_code=403, content={"ok": False, "reason": "cats_away"})
        st = build_status(db.get_last_fed_at("peanut"), "peanut")
        if not st["can_feed"]:
            code = 403 if st["reason"] in ("outside_hours", "wet_food_reserved") else 429
            return JSONResponse(status_code=code, content={"ok": False, **st,
                "message": "而家未到花生可以再食嘅時間"})
        if db.get_fasting("peanut")["active"]:
            return JSONResponse(status_code=403, content={"ok": False, "reason": "fasting"})
        if not s.preview_mode:
            if not ha.is_online() or not await ha.peanut_device_online():
                return JSONResponse(status_code=503, content={"ok": False,
                    "reason": "ha_offline", "message": "花生餵食機暫時離線"})
            if not buffer.stream_online("peanut"):
                return JSONResponse(status_code=503, content={"ok": False,
                    "reason": "stream_offline", "message": "花生直播暫時中斷，未能出糧"})
            try:
                await ha.dispense(s.peanut_feed_portions, "peanut")
            except ha.HAError as exc:
                return JSONResponse(status_code=502, content={"ok": False,
                    "reason": "ha_error", "message": "花生餵食機而家連唔到", "detail": str(exc)})
        fed_at = now()
        db.record_feed(fed_at, ip, s.peanut_feed_portions, pet_id="peanut")
        if s.preview_mode:
            db.add_feed_event(fed_at, source="visitor", note="preview", pet_id="peanut")
        else:
            db.set_visitor_feed_pending(ip, request.headers.get("cf-ipcountry"), fed_at,
                                        "peanut")
    return {"ok": True, "message": f"餵咗花生 {s.peanut_feed_portions} 份乾糧！🐱",
            **build_status(db.get_last_fed_at("peanut"), "peanut")}


@app.post("/admin/feed")
async def admin_feed(request: Request):
    ip = client_ip(request)

    if not check_ip(ip):
        return JSONResponse(
            status_code=429,
            content={"ok": False, "reason": "too_many_requests",
                     "message": "撳得太密啦，唞一唞先"},
        )

    timestamp = request.headers.get("x-admin-timestamp", "")
    signature = request.headers.get("x-admin-signature", "")
    if not verify_admin_signature("POST", "/admin/feed", timestamp, signature):
        return JSONResponse(
            status_code=403,
            content={"ok": False, "reason": "unauthorized",
                     "message": "密碼唔啱或者已過期"},
        )

    async with _feed_lock:
        # Serialize this dispense with the auto-feed boundary check. Without
        # the shared lock, a force-feed at exactly the window end could race
        # the scheduler and both calls could reach Home Assistant.
        async with autofeed.scheduler_lock():
            s = get_settings()
            if not s.preview_mode:
                try:
                    await ha.dispense(s.feed_amount)
                except ha.HAError as exc:
                    return JSONResponse(
                        status_code=502,
                        content={"ok": False, "reason": "ha_error",
                                 "message": "餵食機而家連唔到，遲啲再試",
                                 "detail": str(exc)},
                    )

            fed_at = now()
            db.record_feed(fed_at, f"admin:{ip}", s.feed_amount, source="admin")
            if s.preview_mode:
                db.add_feed_event(fed_at, source="admin", note="preview")
            else:
                # The recorder sees the PetKit counter increase asynchronously.
                # Leave it a short-lived marker so the corresponding feed_event
                # is tagged as admin instead of the generic visitor fallback.
                db.set_admin_feed_pending(fed_at)
            # Force-feed bypasses the cooldown that was already running, but
            # the successful dispense becomes the new public cooldown anchor.
            # Mark any containing auto-feed window covered before releasing
            # the scheduler lock.
            autofeed.mark_windows_covered(fed_at)
            reservation_cancelled = wet_reservation.complete_or_cancel_for_feed(fed_at, "admin")

    new_status = build_status(db.get_last_fed_at())
    return {
        "ok": True,
        "message": (
            "強制餵咗喇！公開餵食 "
            f"{new_status['cooldown_minutes']} 分鐘後再開 🔓🐱"
        ),
        "reservation_cancelled": reservation_cancelled,
        **new_status,
    }


@app.post("/admin/feed-test")
async def admin_feed_test(request: Request):
    ip = client_ip(request)

    if not check_ip(ip):
        return JSONResponse(
            status_code=429,
            content={"ok": False, "reason": "too_many_requests",
                     "message": "撳得太密啦，唞一唞先"},
        )

    timestamp = request.headers.get("x-admin-timestamp", "")
    signature = request.headers.get("x-admin-signature", "")
    if not verify_admin_signature("POST", "/admin/feed-test", timestamp, signature):
        return JSONResponse(
            status_code=403,
            content={"ok": False, "reason": "unauthorized",
                     "message": "密碼唔啱或者已過期"},
        )

    async with _feed_lock:
        s = get_settings()
        if not s.preview_mode:
            pending_at = now()
            db.set_admin_test_pending(pending_at)
            try:
                await ha.dispense(s.feed_amount)
            except ha.HAError as exc:
                db.clear_admin_test_pending()
                return JSONResponse(
                    status_code=502,
                    content={"ok": False, "reason": "ha_error",
                             "message": "餵食機而家連唔到，遲啲再試",
                             "detail": str(exc)},
                )

        fed_at = now()
        # source="admin_test" keeps this out of the public cooldown
        # (last_fed_at). This button is for testing the dispense pipeline
        # itself, not for actually feeding on the visitor's behalf.
        # "admin_test:" (not "admin:") so it's excluded from the public
        # "訪客餵食咗" count the same way, while staying distinguishable in
        # feed_log from a real forced feed via /admin/feed
        db.record_feed(fed_at, f"admin_test:{ip}", s.feed_amount, source="admin_test")
        reservation_cancelled = wet_reservation.complete_or_cancel_for_feed(fed_at, "admin_test")
        if s.preview_mode:
            db.add_feed_event(fed_at, source="admin_test", note="preview")

    new_status = build_status(db.get_last_fed_at())
    return {"ok": True, "message": "模擬出糧完成，冇影響真實統計！🧪🐱",
            "reservation_cancelled": reservation_cancelled, **new_status}


@app.post("/admin/cooldown")
async def admin_set_cooldown(request: Request):
    ip = client_ip(request)

    if not check_ip(ip):
        return JSONResponse(
            status_code=429,
            content={"ok": False, "reason": "too_many_requests",
                     "message": "撳得太密啦，唞一唞先"},
        )

    timestamp = request.headers.get("x-admin-timestamp", "")
    signature = request.headers.get("x-admin-signature", "")
    if not verify_admin_signature("POST", "/admin/cooldown", timestamp, signature):
        return JSONResponse(
            status_code=403,
            content={"ok": False, "reason": "unauthorized",
                     "message": "密碼唔啱或者已過期"},
        )

    try:
        body = await request.json()
    except ValueError:
        body = {}
    value = body.get("cooldown_minutes")
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or not db.COOLDOWN_MINUTES_MIN <= value <= db.COOLDOWN_MINUTES_MAX
    ):
        return JSONResponse(
            status_code=422,
            content={
                "ok": False,
                "reason": "invalid_cooldown_minutes",
                "message": "Cooldown 必須係 120 至 240 之間嘅整數分鐘",
            },
        )

    # Match the force-feed lock order: public feed first, scheduler second.
    # The save therefore cannot race either a visitor dispense or an auto-feed
    # boundary check and leave one request half on the old value.
    async with _feed_lock:
        async with autofeed.scheduler_lock():
            db.set_cooldown_minutes(value)
            reservation_cancelled = any([
                wet_reservation.cancel_if_cooldown_invalid(now(), value, pet)
                for pet in ("roll_roll", "peanut")
            ])
            new_status = build_status(db.get_last_fed_at())

    return {
        "ok": True,
        "message": f"Cooldown 已更新為 {value} 分鐘",
        "reservation_cancelled": reservation_cancelled,
        **new_status,
    }


@app.post("/admin/wet-food")
async def admin_wet_food(request: Request):
    ip = client_ip(request)

    if not check_ip(ip):
        return JSONResponse(
            status_code=429,
            content={"ok": False, "reason": "too_many_requests",
                     "message": "撳得太密啦，唞一唞先"},
        )

    timestamp = request.headers.get("x-admin-timestamp", "")
    signature = request.headers.get("x-admin-signature", "")
    if not verify_admin_signature("POST", "/admin/wet-food", timestamp, signature):
        return JSONResponse(
            status_code=403,
            content={"ok": False, "reason": "unauthorized",
                     "message": "密碼唔啱或者已過期"},
        )

    async with _feed_lock:
        # Wet food is a real owner-provided meal, so it shares the public
        # cooldown and covers an active auto-feed window. It deliberately does
        # not call Home Assistant: no kibble is dispensed and the recorder's
        # PetKit counter never changes.
        async with autofeed.scheduler_lock():
            fed_at = now()
            db.record_feed(
                fed_at,
                f"admin_wet_food:{ip}",
                None,
                source="admin_wet_food",
            )
            db.add_feed_event(fed_at, source="admin_wet_food")
            autofeed.mark_windows_covered(fed_at)
            wet_reservation.complete_or_cancel_for_feed(fed_at, "admin_wet_food")

    new_status = build_status(db.get_last_fed_at())
    return {
        "ok": True,
        "message": "記低咗今餐罐罐！🥫🐱",
        "fed_at": fed_at.isoformat(),
        **new_status,
    }


@app.get("/admin/wet-food-reservation")
async def admin_get_wet_food_reservation(request: Request):
    timestamp = request.headers.get("x-admin-timestamp", "")
    signature = request.headers.get("x-admin-signature", "")
    if not verify_admin_signature("GET", "/admin/wet-food-reservation", timestamp, signature):
        return JSONResponse(status_code=403, content={"ok": False, "reason": "unauthorized"})
    return {"ok": True, "reservations": db.list_wet_reservations(now())}


@app.post("/admin/wet-food-reservation")
async def admin_save_wet_food_reservation(request: Request):
    timestamp = request.headers.get("x-admin-timestamp", "")
    signature = request.headers.get("x-admin-signature", "")
    if not verify_admin_signature("POST", "/admin/wet-food-reservation", timestamp, signature):
        return JSONResponse(status_code=403, content={"ok": False, "reason": "unauthorized"})
    try:
        body = await request.json()
        meal_date = str(body.get("date") or "")
        start = str(body.get("start") or "")
        end = str(body.get("end") or "")
        async with _feed_lock:
            async with autofeed.scheduler_lock():
                reservation = wet_reservation.save(meal_date, start, end, now())
    except (ValueError, TypeError) as exc:
        return JSONResponse(
            status_code=422,
            content={"ok": False, "reason": "invalid_wet_food_reservation", "message": str(exc)},
        )
    return {"ok": True, "reservation": reservation}


@app.post("/admin/wet-food-reservation/cancel")
async def admin_cancel_wet_food_reservation(request: Request):
    timestamp = request.headers.get("x-admin-timestamp", "")
    signature = request.headers.get("x-admin-signature", "")
    if not verify_admin_signature("POST", "/admin/wet-food-reservation/cancel", timestamp, signature):
        return JSONResponse(status_code=403, content={"ok": False, "reason": "unauthorized"})
    try:
        body = await request.json()
        meal_date = str(body.get("date") or "")
    except ValueError:
        meal_date = ""
    async with _feed_lock:
        async with autofeed.scheduler_lock():
            reservation = db.get_wet_reservation(meal_date)
            cancelled = bool(reservation and db.transition_wet_reservation(
                reservation["id"], "cancelled", "admin_cancelled", now()
            ))
    if not cancelled:
        return JSONResponse(status_code=404, content={"ok": False, "reason": "not_found"})
    return {"ok": True}


@app.post("/admin/announcement")
async def admin_set_announcement(request: Request):
    ip = client_ip(request)

    if not check_ip(ip):
        return JSONResponse(
            status_code=429,
            content={"ok": False, "reason": "too_many_requests",
                     "message": "撳得太密啦，唞一唞先"},
        )

    timestamp = request.headers.get("x-admin-timestamp", "")
    signature = request.headers.get("x-admin-signature", "")
    if not verify_admin_signature("POST", "/admin/announcement", timestamp, signature):
        return JSONResponse(
            status_code=403,
            content={"ok": False, "reason": "unauthorized",
                     "message": "密碼唔啱或者已過期"},
        )

    try:
        body = await request.json()
    except ValueError:
        body = {}
    text = str(body.get("text") or "").strip()[:500]
    db.set_announcement(text, now())

    return {"ok": True, "announcement": text}


@app.patch("/admin/fasting")
@app.patch("/pets/peanut/admin/fasting")
async def admin_cats_away(request: Request):
    path = request.url.path
    if not verify_admin_signature("PATCH", path,
                                  request.headers.get("x-admin-timestamp", ""),
                                  request.headers.get("x-admin-signature", "")):
        return JSONResponse(status_code=403, content={"ok": False, "reason": "unauthorized"})
    try:
        body = await request.json()
    except ValueError:
        body = None
    if not isinstance(body, dict) or type(body.get("cats_away")) is not bool:
        return JSONResponse(status_code=422, content={"ok": False, "reason": "invalid_cats_away"})
    pet = "peanut" if path == "/pets/peanut/admin/fasting" else "roll_roll"
    async with _feed_lock, autofeed.scheduler_lock():
        db.set_cats_away(pet, body["cats_away"])
    return {"ok": True, "pet_id": pet, "cats_away": body["cats_away"]}


@app.post("/admin/fasting")
async def admin_set_fasting(request: Request):
    ip = client_ip(request)

    if not check_ip(ip):
        return JSONResponse(
            status_code=429,
            content={"ok": False, "reason": "too_many_requests",
                     "message": "撳得太密啦，唞一唞先"},
        )

    timestamp = request.headers.get("x-admin-timestamp", "")
    signature = request.headers.get("x-admin-signature", "")
    if not verify_admin_signature("POST", "/admin/fasting", timestamp, signature):
        return JSONResponse(
            status_code=403,
            content={"ok": False, "reason": "unauthorized",
                     "message": "密碼唔啱或者已過期"},
        )

    try:
        body = await request.json()
    except ValueError:
        body = {}
    reason = str(body.get("reason") or "").strip()[:200]
    db.set_fasting(True, reason)

    return {"ok": True, "fasting": True, "fasting_reason": reason}


@app.post("/admin/fasting/clear")
async def admin_clear_fasting(request: Request):
    ip = client_ip(request)

    if not check_ip(ip):
        return JSONResponse(
            status_code=429,
            content={"ok": False, "reason": "too_many_requests",
                     "message": "撳得太密啦，唞一唞先"},
        )

    timestamp = request.headers.get("x-admin-timestamp", "")
    signature = request.headers.get("x-admin-signature", "")
    if not verify_admin_signature("POST", "/admin/fasting/clear", timestamp, signature):
        return JSONResponse(
            status_code=403,
            content={"ok": False, "reason": "unauthorized",
                     "message": "密碼唔啱或者已過期"},
        )

    db.set_fasting(False, "")

    return {"ok": True, "fasting": False}


@app.post("/admin/auto-feed")
async def admin_set_auto_feed(request: Request):
    ip = client_ip(request)

    if not check_ip(ip):
        return JSONResponse(
            status_code=429,
            content={"ok": False, "reason": "too_many_requests",
                     "message": "撳得太密啦，唞一唞先"},
        )

    timestamp = request.headers.get("x-admin-timestamp", "")
    signature = request.headers.get("x-admin-signature", "")
    if not verify_admin_signature("POST", "/admin/auto-feed", timestamp, signature):
        return JSONResponse(
            status_code=403,
            content={"ok": False, "reason": "unauthorized",
                     "message": "密碼唔啱或者已過期"},
        )

    try:
        body = await request.json()
    except ValueError:
        body = {}
    windows, invalid = autofeed.normalise_windows(body.get("windows"))
    if invalid:
        return JSONResponse(
            status_code=422,
            content={
                "ok": False,
                "reason": "invalid_auto_feed_window",
                "message": "時段必須同日完結、開始早過結束，而且結束時間最遲係 22:59",
                "invalid_windows": invalid,
            },
        )

    async with autofeed.scheduler_lock():
        deferred = autofeed.replace_windows(windows, now())

    return {
        "ok": True,
        "auto_feed_windows": windows,
        "starts_tomorrow": deferred,
    }


@app.get("/admin/feed-events")
async def admin_feed_events(request: Request):
    path = "/admin/feed-events"
    if not verify_admin_signature("GET", path,
                                  request.headers.get("x-admin-timestamp", ""),
                                  request.headers.get("x-admin-signature", "")):
        return JSONResponse(status_code=403, content={"ok": False, "reason": "unauthorized"})
    try:
        pet_id = request.query_params.get("pet_id", "")
        offset = int(request.query_params.get("offset", "0"))
        events = db.list_feed_events_for_admin(pet_id, limit=21, offset=offset)
    except ValueError:
        return JSONResponse(status_code=422, content={"ok": False, "reason": "invalid_query"})
    return {"ok": True, "events": events[:20], "has_more": len(events) > 20}


@app.post("/admin/feed-event-eaters")
async def admin_feed_event_eaters(request: Request):
    path = "/admin/feed-event-eaters"
    if not verify_admin_signature("POST", path,
                                  request.headers.get("x-admin-timestamp", ""),
                                  request.headers.get("x-admin-signature", "")):
        return JSONResponse(status_code=403, content={"ok": False, "reason": "unauthorized"})
    try:
        body = await request.json()
        if "eater_ids" in body:
            event = db.set_feed_event_eaters(body.get("event_id"), body.get("eater_ids"),
                                             now(), client_ip(request),
                                             body.get("restore_default", False))
        else:  # Compatibility with pages cached before this migration.
            event = db.set_feed_event_eater_mode(body.get("event_id"),
                                                  body.get("eater_mode"), now(),
                                                  client_ip(request))
    except (ValueError, TypeError, AttributeError):
        return JSONResponse(status_code=422, content={"ok": False, "reason": "invalid_eater_mode",
                                                 "message": "請選擇有效嘅餵食事件同進食記錄"})
    if event is None:
        return JSONResponse(status_code=404, content={"ok": False, "reason": "event_not_found"})
    return {"ok": True, "event": event}


@app.get("/admin/history")
async def admin_history(request: Request):
    timestamp = request.headers.get("x-admin-timestamp", "")
    signature = request.headers.get("x-admin-signature", "")
    if not verify_admin_signature("GET", "/admin/history", timestamp, signature):
        return JSONResponse(
            status_code=403,
            content={"ok": False, "reason": "unauthorized",
                     "message": "密碼唔啱或者已過期"},
        )

    today_start = day_start(now())
    if get_settings().preview_mode:
        return {
            "ok": True,
            "petkit_log": [
                event["fed_at"] for event in db.get_feed_events(today_start, "roll_roll")
            ],
        }
    hours = max(0.1, (now() - today_start).total_seconds() / 3600)
    try:
        petkit_log = await ha.get_feed_history(hours=hours)
    except ha.HAError as exc:
        return JSONResponse(
            status_code=502,
            content={"ok": False, "reason": "ha_error",
                      "message": "攞唔到紀錄", "detail": str(exc)},
        )

    # chunked lookback can overshoot into yesterday — keep only today's HK events
    cutoff = today_start.strftime("%Y-%m-%dT%H:%M:%S")
    petkit_log = [t for t in petkit_log if t >= cutoff]

    return {"ok": True, "petkit_log": petkit_log}


@app.get("/activity")
async def activity():
    # today's feed events for the public two-phase activity feed: each row is
    # a real dispense with `clip` NULL until its recording finishes ~1 min
    # later. the frontend expands each into a "fed" line (at fed_at) and, once
    # present, a "clip ready" line (at clip_ready_at)
    return {"ok": True, "events": db.get_feed_events(day_start(now()), "roll_roll")}


@app.get("/pets/peanut/activity")
async def peanut_activity():
    return {"ok": True, "events": db.get_feed_events(day_start(now()), "peanut")}


@app.get("/pets/peanut/recordings")
async def peanut_recordings():
    return {"ok": True, "recordings": recorder.list_recordings("peanut")}


@app.get("/recordings")
async def recordings():
    return {"ok": True, "recordings": recorder.list_recordings()}


@app.get("/health")
async def health():
    return {"ok": True}


@app.api_route("/pets/peanut/admin/{action:path}", methods=["GET", "POST"])
async def peanut_admin_action(request: Request, action: str):
    """Peanut has the same owner tools, with its own meal and schedule state."""
    path = request.url.path
    if not verify_admin_signature(request.method, path,
                                  request.headers.get("x-admin-timestamp", ""),
                                  request.headers.get("x-admin-signature", "")):
        return JSONResponse(status_code=403, content={"ok": False, "reason": "unauthorized"})
    read_actions = {"wet-food-reservation", "history"}
    write_actions = {"feed", "feed-test", "wet-food", "wet-food-reservation",
                     "wet-food-reservation/cancel", "fasting", "fasting/clear", "auto-feed"}
    if (request.method == "GET" and action not in read_actions) or (
        request.method == "POST" and action not in write_actions
    ):
        return JSONResponse(status_code=404, content={"ok": False, "reason": "not_found"})

    pet = "peanut"
    s = get_settings()
    if request.method == "GET" and action == "wet-food-reservation":
        return {"ok": True, "reservations": db.list_wet_reservations(now(), pet)}
    if request.method == "GET" and action == "history":
        today = day_start(now())
        if s.preview_mode:
            entries = [e["fed_at"] for e in db.get_feed_events(today, pet)]
        else:
            try:
                entries = await ha.get_feed_history(
                    hours=max(0.1, (now() - today).total_seconds() / 3600), pet_id=pet)
            except ha.HAError as exc:
                return JSONResponse(status_code=502, content={"ok": False, "reason": "ha_error", "detail": str(exc)})
        return {"ok": True, "petkit_log": [e for e in entries if e[:10] == today.date().isoformat()]}

    try:
        body = await request.json() if action in ("wet-food-reservation",
            "wet-food-reservation/cancel", "fasting", "auto-feed") else {}
    except ValueError:
        body = {}
    if action == "auto-feed":
        windows, invalid = autofeed.normalise_windows(body.get("windows"))
        if invalid:
            return JSONResponse(status_code=422, content={"ok": False, "reason": "invalid_auto_feed_window",
                "message": "時段須同日完結，結束最遲 22:59", "invalid_windows": invalid})
        async with autofeed.scheduler_lock():
            deferred = autofeed.replace_windows(windows, now(), pet)
        return {"ok": True, "auto_feed_windows": windows, "starts_tomorrow": deferred}
    if action == "fasting":
        reason = str(body.get("reason") or "").strip()[:200]
        db.set_fasting(True, reason, pet)
        return {"ok": True, "fasting": True, "fasting_reason": reason}
    if action == "fasting/clear":
        db.set_fasting(False, "", pet)
        return {"ok": True, "fasting": False}
    if action == "wet-food-reservation":
        try:
            async with _feed_lock:
                async with autofeed.scheduler_lock():
                    reservation = wet_reservation.save(str(body.get("date") or ""),
                        str(body.get("start") or ""), str(body.get("end") or ""), now(), pet)
        except (ValueError, TypeError) as exc:
            return JSONResponse(status_code=422, content={"ok": False,
                "reason": "invalid_wet_food_reservation", "message": str(exc)})
        return {"ok": True, "reservation": reservation}
    if action == "wet-food-reservation/cancel":
        async with _feed_lock:
            async with autofeed.scheduler_lock():
                reservation = db.get_wet_reservation(str(body.get("date") or ""), pet)
                cancelled = bool(reservation and db.transition_wet_reservation(
                    reservation["id"], "cancelled", "admin_cancelled", now()))
        return {"ok": True} if cancelled else JSONResponse(status_code=404,
            content={"ok": False, "reason": "not_found"})

    if action == "feed-test":
        async with _feed_lock:
            if not s.preview_mode:
                db.set_admin_test_pending(now(), pet)
                try:
                    await ha.dispense(s.peanut_feed_portions, pet)
                except ha.HAError as exc:
                    db.clear_admin_test_pending(pet)
                    return JSONResponse(status_code=502, content={"ok": False, "reason": "ha_error", "detail": str(exc)})
            fed_at = now()
            db.record_feed(fed_at, f"admin_test:{client_ip(request)}", s.peanut_feed_portions,
                           source="admin_test", pet_id=pet)
            cancelled = wet_reservation.complete_or_cancel_for_feed(fed_at, "admin_test", pet)
            if s.preview_mode:
                db.add_feed_event(fed_at, source="admin_test", note="preview", pet_id=pet)
        return {"ok": True, "message": "花生模擬出糧完成", "reservation_cancelled": cancelled,
                **build_status(db.get_last_fed_at(pet), pet)}

    async with _feed_lock:
        async with autofeed.scheduler_lock():
            if action == "feed" and not s.preview_mode:
                try:
                    await ha.dispense(s.peanut_feed_portions, pet)
                except ha.HAError as exc:
                    return JSONResponse(status_code=502, content={"ok": False, "reason": "ha_error", "detail": str(exc)})
            fed_at = now()
            if action == "feed":
                db.record_feed(fed_at, f"admin:{client_ip(request)}", s.peanut_feed_portions,
                               source="admin", pet_id=pet)
                if s.preview_mode:
                    db.add_feed_event(fed_at, source="admin", note="preview", pet_id=pet)
                else:
                    db.set_admin_feed_pending(fed_at, pet)
                source = "admin"
            else:
                db.record_feed(fed_at, f"admin_wet_food:{client_ip(request)}", None,
                               source="admin_wet_food", pet_id=pet)
                db.add_feed_event(fed_at, source="admin_wet_food", pet_id=pet)
                source = "admin_wet_food"
            autofeed.mark_windows_covered(fed_at, pet)
            cancelled = wet_reservation.complete_or_cancel_for_feed(fed_at, source, pet)
    return {"ok": True, "message": "記低咗花生今餐罐罐！" if action == "wet-food" else "強制餵咗花生！",
            "reservation_cancelled": cancelled, **build_status(db.get_last_fed_at(pet), pet)}
