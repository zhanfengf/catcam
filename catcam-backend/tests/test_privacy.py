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
