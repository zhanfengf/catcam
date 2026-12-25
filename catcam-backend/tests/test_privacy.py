import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch, AsyncMock, Mock

from fastapi.testclient import TestClient

from app import db, main, privacy, recorder


class CameraPrivacyTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        db.init_db(str(Path(self.tmp.name) / "test.db"))
        self.old = privacy._state
        privacy.load()

    def tearDown(self):
        privacy._state = self.old
        db._conn.close()
        db._conn = None
        self.tmp.cleanup()

    async def test_independent_and_restart(self):
        await privacy.update("sidecam", True)
        self.assertFalse(privacy.blocked("peanut"))
        await privacy.update("peanut", True)
        self.assertFalse(privacy.blocked("roll_roll"))
        await privacy.update("peanut", False)
        privacy.load()
        self.assertTrue(privacy.blocked("sidecam"))
        await privacy.update("all", False)
        await privacy.update("peanut", True)
        self.assertTrue(privacy.blocked("sidecam"))

    async def test_visitor_block_and_stale_admin(self):
        client = TestClient(main.app)
        path = "/admin/privacy/all/close/0"
        with patch.object(main, "verify_admin_signature", return_value=False):
            self.assertEqual(client.post(path).status_code, 403)
        with patch.object(main, "verify_admin_signature", return_value=True):
            self.assertTrue(client.post(path).json()["ok"])
            self.assertEqual(client.post("/admin/privacy/all/open/0").status_code, 409)
        with patch.object(main, "check_ip", return_value=True), patch.object(main, "get_settings"):
            for path in ["/feed", "/pets/peanut/feed"]:
                res = client.post(path)
                self.assertEqual(res.status_code, 403)
                self.assertEqual(res.json()["reason"], "privacy")

    async def test_no_clip_during_and_after_privacy(self):
        with patch.object(recorder, "_capture", new_callable=AsyncMock) as capture, \
             patch.object(recorder, "recordings_dir", return_value=Path(self.tmp.name)), \
             patch.object(recorder, "get_settings", return_value=Mock(pre_roll_seconds=10,notify_auto_feeds=True)), \
             patch.object(recorder, "_notify_auto_feed", new_callable=AsyncMock) as notify:
            await privacy.update("peanut", True)
            for active in [True, False]:
                await privacy.update("peanut", active)
                await recorder._record_clip(datetime.now(timezone.utc), source="auto", pet_id="peanut")
            capture.assert_not_awaited()
            self.assertEqual(notify.await_count, 2)

    async def test_in_flight_export_discarded(self):
        async def capture(when, pet, candidate, settings, stamp):
            candidate.write_bytes(b"unfinished")
            await privacy.update(pet, True)
            await privacy.update(pet, False)

        with patch.object(recorder, "_capture", side_effect=capture), \
             patch.object(recorder, "recordings_dir", return_value=Path(self.tmp.name)), \
             patch.object(recorder, "get_settings", return_value=Mock(pre_roll_seconds=10)):
            await recorder._record_clip(datetime.now(timezone.utc))
            self.assertFalse(list(Path(self.tmp.name).rglob("*.mp4")))

    async def test_activity_pending_only_during_real_capture(self):
        when = main.now()
        for pet in ("peanut", "roll_roll"):
            db.add_feed_event(when, source="admin", pet_id=pet)

        def pending(pet):
            return main._public_activity(pet)["events"][0]["clip_pending"]

        async def capture(at, pet, candidate, settings, stamp):
            self.assertTrue(pending("peanut"))
            self.assertFalse(pending("roll_roll"))
            await privacy.update("peanut", True)
            self.assertFalse(pending("peanut"))
            await privacy.update("peanut", False)
            self.assertFalse(pending("peanut"))
            raise OSError("capture interrupted")

        with patch.object(recorder, "_capture", side_effect=capture) as job, \
             patch.object(recorder, "recordings_dir", return_value=Path(self.tmp.name)), \
             patch.object(recorder, "get_settings", return_value=Mock(pre_roll_seconds=10)):
            self.assertFalse(pending("peanut"))
            with self.assertRaises(OSError):
                await recorder._record_clip(when, pet_id="peanut")
            self.assertNotIn(("peanut", when.isoformat()), recorder._capturing)
            await privacy.update("peanut", True)
            await recorder._record_clip(when, pet_id="peanut")
            job.assert_awaited_once()
            self.assertFalse(pending("peanut"))

    async def test_preview_cannot_reopen_live_camera(self):
        await privacy.update("roll_roll", True)
        live = dict(revision=8, peanut=True, sidecam=True, roll_roll=False)
        with patch.object(privacy, "get_settings", return_value=Mock(preview_mode=True)), \
             patch.object(privacy.httpx.AsyncClient, "get", new_callable=AsyncMock,
                          return_value=Mock(json=lambda: live)):
            status = await privacy.public_snapshot()
            self.assertTrue(all(status[k] for k in ("peanut", "roll_roll", "sidecam")))
            self.assertEqual(status["liveRevision"], 8)
            self.assertEqual(privacy.upstream_url("camera-side", 1986, "sidecam"),
                             "ws://127.0.0.1:8080/camera-side/ws?src=sidecam")

    def window(self, key="peanut", start="23:00", end="07:00", days=None):
        return dict(camera=key, start=start, end=end, enabled=True,
                    days=[6] if days is None else days)

    def test_sunday_crosses_week_boundary(self):
        rows = [self.window()]
        for instant, active in [("2026-12-27T14:59:59", False),
                                ("2026-12-27T15:00:00", True),
                                ("2026-12-27T16:00:00", True),
                                ("2026-12-27T22:59:59", True),
                                ("2026-12-27T23:00:00", False),
                                ("2026-12-28T15:00:00", False)]:
            utc = datetime.fromisoformat(instant).replace(tzinfo=timezone.utc)
            self.assertEqual(privacy.active_cameras(rows, utc), ["peanut"] if active else [])

    def test_schedule_validation(self):
        for row in [self.window("missing"), self.window(days=[]), self.window(days=[True]),
                    self.window(days=[7]), self.window(start="00:60"),
                    self.window(end="24:00"), self.window(start="07:00")]:
            with self.assertRaises(ValueError):
                privacy.validate_schedule([row])

    async def test_overlap_no_gap_and_restart_manual_priority(self):
        with patch.object(privacy, "datetime") as clock:
            def at(stamp):
                clock.now.return_value = datetime.fromisoformat(stamp + "+08:00")
            at("2026-12-27T22:59")
            await privacy.save_schedule([self.window(), self.window("all","06:00","08:00",[0])])
            self.assertFalse(privacy.blocked("peanut"))
            at("2026-12-27T23:00")
            self.assertTrue(privacy.blocked("peanut"))
            await privacy.reconcile()
            self.assertTrue(privacy.blocked("sidecam"))
            self.assertFalse(privacy.blocked("roll_roll"))
            await privacy.update("peanut", True)
            at("2026-12-28T06:00")
            privacy.load()
            await privacy.reconcile()
            self.assertTrue(privacy.blocked("roll_roll"))
            at("2026-12-28T07:00")
            await privacy.reconcile()
            self.assertTrue(privacy.blocked("peanut"))
            at("2026-12-28T08:00")
            privacy.load()
            await privacy.reconcile()
            self.assertFalse(privacy.blocked("roll_roll"))
            self.assertTrue(privacy.blocked("peanut"))
            self.assertTrue(privacy.blocked("sidecam"))
            await privacy.update("peanut", False)
            self.assertFalse(privacy.blocked("peanut"))

    async def test_manual_release_does_not_cancel_auto(self):
        with patch.object(privacy, "datetime") as clock:
            clock.now.return_value = datetime(2026,12,27,23,30,tzinfo=privacy.HK)
            await privacy.update("all",True)
            await privacy.save_schedule([self.window("sidecam")])
            await privacy.update("all",False)
            self.assertFalse(privacy.blocked("peanut"))
            self.assertTrue(privacy.blocked("sidecam"))
            await privacy.save_schedule([{**self.window("sidecam"), "enabled":False}])
            self.assertFalse(privacy.blocked("sidecam"))

    async def test_signed_schedule_hidden_from_public_and_conflicts(self):
        import hashlib
        import hmac
        import json
        import time
        client = TestClient(main.app)
        path = "/admin/privacy/schedule"
        body = json.dumps([self.window()]).encode()
        def headers(method, route):
            ts = str(int(time.time()))
            msg = f"{method}:{route}:{ts}".encode()
            return {"x-admin-timestamp": ts, "x-admin-signature": hmac.new(b"dummy",msg,hashlib.sha256).hexdigest()}
        with patch.object(main,"get_settings",return_value=Mock(admin_token="dummy",admin_sig_window_seconds=60)):
            self.assertEqual(client.get(path).status_code,403)
            url = path + "/0"
            signed = headers("POST",url + ":" + hashlib.sha256(body).hexdigest())
            self.assertEqual(client.post(url,content=b"[]",headers=signed).status_code,403)
            self.assertEqual(client.post(url,content=body,headers=signed).status_code,200)
            self.assertEqual(client.post(url,content=body,headers=signed).status_code,409)
            self.assertEqual(client.get(path,headers=headers("GET",path)).json()["schedule"],[self.window()])
            self.assertNotIn("schedule",client.get("/privacy").json())
