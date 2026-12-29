import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from types import SimpleNamespace

from app import camera_recovery as cam, db, streamwatch as sw


class CycleTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db.init_db(str(Path(tmp.name) / "test.db"))
        self.addCleanup(db._conn.close)
        self.clock = 100000.
        self.calls = []
        self.private = self.online = False
        self.setting = SimpleNamespace(preview_mode=False, stream_auto_recover=True,
                                       downstairs_camera_recovery=True)
        self.state = "on"
        self.enterContext(patch.object(cam, "time", SimpleNamespace(
            time=lambda: self.clock, monotonic=lambda: self.clock)))
        self.enterContext(patch.object(cam, "get_settings", return_value=self.setting))
        self.enterContext(patch.object(sw, "get_settings", return_value=self.setting))
        self.enterContext(patch.object(cam.buffer, "stream_online", lambda pet: self.online))
        self.enterContext(patch.object(cam.privacy, "blocked", lambda pet: self.private))
        self.enterContext(patch.object(cam, "_switch", self.switch))
        self.enterContext(patch.object(cam.asyncio, "sleep", self.sleep))
        self.enterContext(patch.object(sw, "_last_petkit_reload", None))
        self.enterContext(patch.object(sw, "_states", {
            k: sw.WatchState(down_since=1) for k in ("roll_roll", "peanut")}))

    async def sleep(self, seconds):
        self.clock += seconds

    async def switch(self, action=None):
        if action:
            self.calls.append((action, self.clock))
            self.state = action
            return "accepted"
        return self.state

    async def test_stages_and_video(self):
        with patch.object(sw.ha, "reload_petkit", AsyncMock()), \
             patch.object(sw, "_restart_go2rtc", return_value=True):
            await sw._recover("peanut")
            self.assertFalse(self.calls)
            self.clock = 100000.
            await sw._recover(cam.PET)
        self.assertEqual(self.calls, [("off", 100115.), ("on", 100130.)])
        record = cam.load()
        self.assertTrue(record["off_confirmed"])
        self.clock += 105
        cam.observe(record, True)
        self.clock += 75
        cam.observe(record, True)
        self.assertEqual(cam.load()["first_video_seconds"], 105)
        self.assertEqual(cam.load()["step"], "video_online")

    async def test_skip_unavailable_private_recovered_preview(self):
        for self.state in ("off", "unavailable", "unknown"):
            await cam.cycle(lambda: True)
        self.state = "on"
        self.private = True
        await cam.cycle(lambda: True)
        self.private = False
        self.online = True
        await cam.cycle(lambda: True)
        self.online = False
        await cam.cycle(lambda: False)
        self.setting.preview_mode = True
        await cam.cycle(lambda: True)
        self.assertFalse(self.calls)

    async def test_timeout_restore_and_no_second_cycle(self):
        async def uncertain(action=None):
            result = await self.switch(action)
            return "unknown" if action == "off" else result
        with patch.object(cam, "_switch", uncertain):
            await cam.cycle(lambda: True)
        self.clock += 180
        cam.observe(cam.load(), False)
        self.assertEqual(cam.load()["step"], "video_offline")
        self.clock += 4000
        await cam.cycle(lambda: True)
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(self.state, "on")

    async def test_restart_and_privacy(self):
        self.state = "off"
        cam._save(dict(locked=True, started=self.clock, restore_pending=True, privacy_stamp=0), "off_requested")
        self.private = True
        self.assertFalse(await cam.restore(cam.load()))
        self.assertFalse(self.calls)
        self.private = False
        self.assertTrue(await cam.restore(cam.load()))
        self.assertEqual(self.state, "on")
        self.assertFalse(cam.load()["restore_pending"])
        self.private = True
        cam.observe(cam.load(), False)
        self.assertEqual(cam.load()["step"], "privacy_interrupted")

    async def test_transient_video(self):
        await cam.cycle(lambda: True)
        self.clock += 45
        cam.observe(cam.load(), True)
        self.clock += 135
        cam.observe(cam.load(), False)
        self.assertEqual(cam.load()["first_video_seconds"], 45)
        self.assertEqual(cam.load()["step"], "video_offline")

    async def test_monitor_restarts_after_off_and_unlocks_after_stable_video(self):
        self.state = "off"
        cam._save(dict(locked=True, started=self.clock, restore_pending=True, privacy_stamp=0), "off_requested")
        async def advance(seconds):
            self.clock += seconds
            if seconds == 15:
                self.online = True
                if self.clock > 100330:
                    raise asyncio.CancelledError
        import asyncio
        with patch.object(sw, "time", cam.time), patch.object(cam.asyncio, "sleep", advance):
            with self.assertRaises(asyncio.CancelledError):
                await sw._monitor_camera()
        self.assertEqual(self.calls, [("on", 100000.)])
        self.assertFalse(cam.load()["locked"])
        self.assertEqual(cam.load()["step"], "video_online")
        self.online = False
        await cam.cycle(lambda: True)
        self.assertEqual(len(self.calls), 1)

    async def test_off_failure_keeps_restore_intent(self):
        async def unavailable(action=None):
            if action == "on":
                return "unknown"
            return await self.switch(action)
        with patch.object(cam, "_switch", unavailable):
            await cam.cycle(lambda: True)
        self.assertTrue(cam.load()["restore_pending"])
        self.assertEqual(cam.load()["step"], "restore_unconfirmed")
        self.assertTrue(await cam.restore(cam.load()))
        self.assertFalse(cam.load()["restore_pending"])
