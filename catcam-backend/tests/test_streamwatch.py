import unittest
import asyncio
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

from app import ha, streamwatch


HKT = ZoneInfo("Asia/Hong_Kong")


class StreamWatchTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.old_states = streamwatch._states
        self.old_last_reload = streamwatch._last_petkit_reload
        streamwatch._last_petkit_reload = None
        streamwatch._states = {
            "roll_roll": streamwatch.WatchState(),
            "peanut": streamwatch.WatchState(),
        }

    def tearDown(self):
        streamwatch._states = self.old_states
        streamwatch._last_petkit_reload = self.old_last_reload

    async def test_stream_alert_retries_after_telegram_failure(self):
        settings = SimpleNamespace(telegram_bot_token="test-token", telegram_chat_id="123")
        with (
            patch.object(streamwatch, "get_settings", return_value=settings),
            patch.object(streamwatch.notify, "send", new_callable=AsyncMock,
                         side_effect=[False, False, True]) as send,
            patch.object(streamwatch.asyncio, "sleep", new_callable=AsyncMock) as sleep,
        ):
            self.assertTrue(await streamwatch._send_with_retry("🟢 直播恢復"))
            self.assertEqual(send.await_count, 3)
            self.assertEqual([call.args[0] for call in sleep.await_args_list], [3, 10])

    async def test_upstairs_alerts_once_then_recovers_with_own_bridge(self):
        sent = []
        current = {"peanut": False, "roll_roll": True}
        clock = [0.0]
        settings = SimpleNamespace(stream_recover_after_seconds=75,
                                   stream_auto_recover=True,
                                   stream_recover_cooldown_seconds=300)
        at = datetime(2026, 12, 21, 18, 30, tzinfo=HKT)
        with (
            patch.object(streamwatch.buffer, "stream_online", side_effect=lambda pet: current[pet]),
            patch.object(streamwatch, "time", SimpleNamespace(monotonic=lambda: clock[0])),
            patch.object(streamwatch, "get_settings", return_value=settings),
            patch.object(streamwatch, "hong_kong_now", return_value=at),
            patch.object(streamwatch, "_push", side_effect=sent.append),
            patch.object(streamwatch, "_recover", new_callable=AsyncMock) as recover,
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
            self.assertIn("重啟樓上串流", sent[0])
            await asyncio.sleep(0)
            recover.assert_awaited_once_with("peanut")
            current["peanut"] = True
            clock[0] = 120
            await streamwatch._check_one("peanut")
            self.assertEqual(len(sent), 2)
            self.assertIn("🟢 直播恢復", sent[1])
            self.assertIn("中斷時間：約 120 秒", sent[1])
            await streamwatch._check_one("roll_roll")
            self.assertEqual(len(sent), 2)
            recover.assert_awaited_once_with("peanut")

    async def test_downstairs_repair_stays_on_downstairs_and_obeys_retry_interval(self):
        sent = []
        clock = [0.0]
        settings = SimpleNamespace(stream_recover_after_seconds=75,
                                   stream_auto_recover=True,
                                   stream_recover_cooldown_seconds=300)
        with (
            patch.object(streamwatch.buffer, "stream_online",
                         side_effect=lambda pet: pet == "peanut"),
            patch.object(streamwatch, "time", SimpleNamespace(monotonic=lambda: clock[0])),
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
            self.assertEqual(len(sent), 1)
            recover.assert_awaited_once_with("roll_roll")
            clock[0] = 90
            await streamwatch._check_one("roll_roll")
            self.assertEqual(len(sent), 1)
            recover.assert_awaited_once()
            clock[0] = 375
            await streamwatch._check_one("roll_roll")
            await asyncio.sleep(0)
            self.assertEqual(recover.await_count, 2)
            recover.assert_awaited_with("roll_roll")

    async def test_two_outages_share_one_ha_reload_and_restart_separate_bridges(self):
        settings = SimpleNamespace(
            go2rtc_restart_trigger="/tmp/roll-restart.trigger",
            go2rtc_peanut_restart_trigger="/tmp/peanut-restart.trigger",
        )
        with (
            patch.object(streamwatch, "get_settings", return_value=settings),
            patch.object(streamwatch.ha, "reload_petkit", new_callable=AsyncMock) as reload,
            patch.object(streamwatch.asyncio, "sleep", new_callable=AsyncMock),
            patch.object(streamwatch, "time", SimpleNamespace(monotonic=lambda: 100.0)),
            patch.object(streamwatch.buffer, "stream_online", return_value=False),
            patch.object(streamwatch, "_restart_go2rtc", return_value=True) as restart,
        ):
            await asyncio.gather(
                streamwatch._recover("roll_roll"),
                streamwatch._recover("peanut"),
            )
            self.assertEqual(reload.await_count, 1)
            self.assertIn(reload.await_args.args[0], {"roll_roll", "peanut"})
            self.assertEqual(restart.call_count, 2)
            self.assertEqual({call.args[0] for call in restart.call_args_list},
                             {"roll_roll", "peanut"})

        streamwatch._last_petkit_reload = None
        with (
            patch.object(streamwatch.ha, "reload_petkit", new_callable=AsyncMock) as reload,
            patch.object(streamwatch.asyncio, "sleep", new_callable=AsyncMock),
            patch.object(streamwatch.buffer, "stream_online", return_value=True),
            patch.object(streamwatch, "_restart_go2rtc") as restart,
        ):
            await streamwatch._recover("peanut")
            reload.assert_awaited_once_with("peanut")
            restart.assert_not_called()

        with (
            patch.object(streamwatch, "get_settings", return_value=settings),
            patch("pathlib.Path.touch", autospec=True) as touch,
        ):
            self.assertTrue(streamwatch._restart_go2rtc("peanut"))
            touch.assert_called_once_with(Path("/tmp/peanut-restart.trigger"))

    async def test_ha_reload_targets_upstairs_camera_entity(self):
        settings = SimpleNamespace(
            ha_token="test-token", ha_url="http://ha-test",
            peanut_camera_entity="camera.yumshare_dual_hopper_2",
        )
        with (
            patch.object(ha, "get_settings", return_value=settings),
            patch.object(ha.httpx, "AsyncClient") as client,
        ):
            post = AsyncMock(return_value=SimpleNamespace(status_code=200))
            client.return_value.__aenter__.return_value.post = post
            await ha.reload_petkit("peanut")
            self.assertEqual(post.await_args.kwargs["json"],
                             {"entity_id": "camera.yumshare_dual_hopper_2"})
