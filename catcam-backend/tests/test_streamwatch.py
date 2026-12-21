import unittest
import asyncio
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

from app import streamwatch


HKT = ZoneInfo("Asia/Hong_Kong")


class StreamWatchTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.old_states = streamwatch._states
        streamwatch._states = {
            "roll_roll": streamwatch.WatchState(),
            "peanut": streamwatch.WatchState(),
        }

    def tearDown(self):
        streamwatch._states = self.old_states

    async def test_upstairs_alerts_once_then_recovers_without_touching_downstairs(self):
        sent = []
        current = {"peanut": False, "roll_roll": True}
        clock = [0.0]
        settings = SimpleNamespace(stream_recover_after_seconds=75,
                                   stream_auto_recover=False,
                                   stream_recover_cooldown_seconds=300)
        at = datetime(2026, 12, 21, 18, 30, tzinfo=HKT)
        with (
            patch.object(streamwatch.buffer, "stream_online", side_effect=lambda pet: current[pet]),
            patch.object(streamwatch.time, "monotonic", side_effect=lambda: clock[0]),
            patch.object(streamwatch, "get_settings", return_value=settings),
            patch.object(streamwatch, "hong_kong_now", return_value=at),
            patch.object(streamwatch, "_push", side_effect=sent.append),
            patch.object(streamwatch, "_recover") as recover,
        ):
            await streamwatch._check_one("peanut")
            clock[0] = 60
            await streamwatch._check_one("peanut")
            self.assertEqual(sent, [])
            clock[0] = 75
            await streamwatch._check_one("peanut")
            clock[0] = 90
            await streamwatch._check_one("peanut")
            self.assertEqual(len(sent), 1)
            self.assertIn("🔴 直播中斷", sent[0])
            self.assertIn("📍 位置：樓上｜花生機", sent[0])
            self.assertIn("🕐 時間：2026-12-21 18:30（香港時間）", sent[0])
            current["peanut"] = True
            clock[0] = 120
            await streamwatch._check_one("peanut")
            self.assertEqual(len(sent), 2)
            self.assertIn("🟢 直播恢復", sent[1])
            self.assertIn("中斷時間：約 120 秒", sent[1])
            await streamwatch._check_one("roll_roll")
            self.assertEqual(len(sent), 2)
            recover.assert_not_called()

    async def test_downstairs_repair_stays_on_downstairs_and_obeys_retry_interval(self):
        sent = []
        clock = [0.0]
        settings = SimpleNamespace(stream_recover_after_seconds=75,
                                   stream_auto_recover=True,
                                   stream_recover_cooldown_seconds=300)
        with (
            patch.object(streamwatch.buffer, "stream_online", return_value=False),
            patch.object(streamwatch.time, "monotonic", side_effect=lambda: clock[0]),
            patch.object(streamwatch, "get_settings", return_value=settings),
            patch.object(streamwatch, "_push", side_effect=sent.append),
            patch.object(streamwatch, "_recover", new_callable=AsyncMock) as recover,
        ):
            await streamwatch._check_one("roll_roll")
            await streamwatch._check_one("peanut")
            clock[0] = 75
            await streamwatch._check_one("roll_roll")
            await streamwatch._check_one("peanut")
            await asyncio.sleep(0)
            self.assertEqual(len(sent), 2)
            recover.assert_awaited_once()
            clock[0] = 90
            await streamwatch._check_one("roll_roll")
            self.assertEqual(len(sent), 2)
            recover.assert_awaited_once()
            clock[0] = 375
            await streamwatch._check_one("roll_roll")
            await asyncio.sleep(0)
            self.assertEqual(recover.await_count, 2)
