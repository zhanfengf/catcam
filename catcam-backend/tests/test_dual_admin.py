import asyncio
import hashlib
import hmac
import sqlite3
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

from starlette.requests import Request

from app import autofeed, db, main, recorder, wet_reservation
from app.scheduling import build_status


HKT = ZoneInfo("Asia/Hong_Kong")


class DualAdminTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        db.init_db(str(Path(self.tmp.name) / "catcam.db"))
        db.set_cooldown_minutes(180)

    def tearDown(self):
        db._conn.close()
        db._conn = None
        self.tmp.cleanup()

    async def test_schedules_reservations_and_fasting_are_independent(self):
        at = datetime(2026, 11, 3, 12, tzinfo=HKT)
        autofeed.replace_windows(["17:00-17:30"], at)
        autofeed.replace_windows(["18:00-18:30"], at, "peanut")
        db.set_fasting(True, pet_id="peanut")
        wet_reservation.save("2026-11-03", "18:30", "19:30", at, "peanut")
        wet_reservation.save("2026-11-03", "22:30", "22:45", at)
        self.assertEqual(db.get_auto_feed_windows(), ["17:00-17:30"])
        self.assertEqual(db.get_auto_feed_windows("peanut"), ["18:00-18:30"])
        self.assertFalse(db.get_fasting()["active"])
        self.assertTrue(db.get_fasting("peanut")["active"])
        self.assertEqual(db.get_wet_reservation("2026-11-03")["pet_id"], "roll_roll")
        self.assertIsNotNone(db.get_wet_reservation("2026-11-03", "peanut"))
        during = at.replace(hour=18, minute=29)
        with patch("app.scheduling.now", return_value=during):
            self.assertNotEqual(build_status(None)["reason"], "wet_food_reserved")
            self.assertEqual(build_status(None, "peanut")["reason"], "wet_food_reserved")

    async def test_away_pauses_only_selected_feeder_and_preserves_fasting(self):
        at = datetime(2026, 11, 3, 18, 30, tzinfo=HKT)
        settings = SimpleNamespace(preview_mode=True, peanut_feed_portions=1, feed_amount=10)
        for pet in ("peanut", "roll_roll"):
            db.set_auto_feed_windows(["18:00-18:30"], pet)
        db.set_cats_away("roll_roll", True)
        with patch.object(autofeed, "now", return_value=at), patch.object(autofeed, "get_settings", return_value=settings):
            await autofeed._check_once_locked("roll_roll")
            await autofeed._check_once_locked("peanut")
            self.assertIsNone(db.get_last_fed_at("roll_roll"))
            self.assertEqual(db.get_last_fed_at("peanut"), at)
            db.set_fasting(True, "vet", "roll_roll")
            db.set_cats_away("roll_roll", False)
            await autofeed._check_once_locked("roll_roll")
            self.assertIsNone(db.get_last_fed_at("roll_roll"))
            self.assertEqual(db.get_fasting(), {"active": True, "reason": "vet"})
            db.set_fasting(False)
            await autofeed._check_once_locked("roll_roll")
            self.assertEqual(db.get_last_fed_at("roll_roll"), at)

    async def test_auto_feed_for_peanut_updates_only_peanut(self):
        at = datetime(2026, 11, 3, 18, 30, tzinfo=HKT)
        db.set_auto_feed_windows(["18:00-18:30"], "peanut")
        settings = SimpleNamespace(preview_mode=True, peanut_feed_portions=1, feed_amount=10)
        with patch.object(autofeed, "now", return_value=at), patch.object(autofeed, "get_settings", return_value=settings):
            await autofeed._check_once_locked("peanut")
            await autofeed._check_once_locked("peanut")
        self.assertEqual(db.get_last_fed_at("peanut"), at)
        self.assertIsNone(db.get_last_fed_at())
        self.assertEqual(len(db.get_feed_events(at.replace(hour=0), "peanut")), 1)
        self.assertEqual(db.get_auto_feed_handled("peanut")["18:00-18:30"], "2026-11-03")
        self.assertEqual(db.get_auto_feed_handled(), {})

    async def test_peanut_admin_signed_path_and_wet_food(self):
        token = "test-secret"
        path = "/pets/peanut/admin/wet-food"
        timestamp = str(int(time.time()))
        signature = hmac.new(token.encode(), f"POST:{path}:{timestamp}".encode(), hashlib.sha256).hexdigest()
        request = Request({"type": "http", "method": "POST", "path": path,
            "headers": [(b"x-admin-timestamp", timestamp.encode()),
                        (b"x-admin-signature", signature.encode())],
            "client": ("127.0.0.1", 1234)})
        settings = SimpleNamespace(admin_token=token, admin_sig_window_seconds=300,
                                   preview_mode=True, client_ip_header="cf-connecting-ip")
        with patch.object(main, "get_settings", return_value=settings):
            result = await main.peanut_admin_action(request, "wet-food")
        self.assertTrue(result["ok"])
        self.assertIsNotNone(db.get_last_fed_at("peanut"))
        self.assertIsNone(db.get_last_fed_at())
        self.assertEqual(db.get_feed_events(datetime(2026, 1, 1, tzinfo=HKT), "peanut")[-1]["source"], "admin_wet_food")
        self.assertEqual(recorder._resolve_feed_source(datetime.now(HKT), "roll_roll")[0], "petkit")


class LegacyReservationMigrationTests(unittest.TestCase):
    def test_existing_roll_reservation_stays_roll_and_peanut_can_book_same_day(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "old.db")
            conn = sqlite3.connect(path)
            conn.execute("CREATE TABLE wet_food_reservation (id INTEGER PRIMARY KEY, meal_date TEXT NOT NULL, starts_at TEXT NOT NULL, ends_at TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'scheduled', reason TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, notify_pending INTEGER NOT NULL DEFAULT 0)")
            conn.execute("CREATE UNIQUE INDEX wet_food_one_active_day ON wet_food_reservation(meal_date) WHERE status='scheduled'")
            conn.execute("INSERT INTO wet_food_reservation (meal_date, starts_at, ends_at, created_at, updated_at) VALUES ('2026-11-03', '2026-11-03T20:00:00+08:00', '2026-11-03T21:00:00+08:00', '2026-11-03T12:00:00+08:00', '2026-11-03T12:00:00+08:00')")
            conn.commit()
            conn.close()
            try:
                db.init_db(path)
                self.assertEqual(db.get_wet_reservation("2026-11-03")["pet_id"], "roll_roll")
                at = datetime(2026, 11, 3, 12, tzinfo=HKT)
                wet_reservation.save("2026-11-03", "18:30", "19:30", at, "peanut")
                self.assertEqual(db.get_wet_reservation("2026-11-03", "peanut")["pet_id"], "peanut")
            finally:
                db._conn.close()
                db._conn = None
