"""A later eating correction must never change which feeder dispensed."""

import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from app import db


HK = ZoneInfo("Asia/Hong_Kong")


class FeedEventEaterTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tempdir.name) / "catcam.db")
        db.init_db(self.db_path)

    def tearDown(self):
        if db._conn is not None:
            db._conn.close()
            db._conn = None
        self.tempdir.cleanup()

    def test_both_feeders_can_mark_both_or_only_the_other_cat(self):
        fed_at = datetime(2026, 12, 21, 12, 0, tzinfo=HK)
        db.record_feed(fed_at, "visitor", 10, pet_id="roll_roll")
        db.record_feed(fed_at, "visitor", 1, pet_id="peanut")
        db.add_feed_event(fed_at, pet_id="roll_roll")
        db.add_feed_event(fed_at, pet_id="peanut")
        roll = db.get_feed_events(fed_at, "roll_roll")[0]
        peanut = db.get_feed_events(fed_at, "peanut")[0]

        self.assertEqual(roll["eaters"], ["roll_roll"])
        self.assertEqual(peanut["eaters"], ["peanut"])
        db.set_feed_event_eater_mode(roll["id"], "both", fed_at + timedelta(hours=1), "admin")
        corrected = db.set_feed_event_eater_mode(peanut["id"], "other",
                                                  fed_at + timedelta(hours=1), "admin")
        self.assertEqual(db.get_feed_events(fed_at, "roll_roll")[0]["eaters"],
                         ["roll_roll", "peanut"])
        self.assertEqual(corrected["eaters"], ["roll_roll"])
        self.assertEqual(corrected["pet_id"], "peanut")
        self.assertEqual(db.get_last_fed_at(), fed_at)
        self.assertEqual(db.get_last_fed_at("peanut"), fed_at)
        self.assertEqual(len(db.get_feed_events(fed_at)), 2)

        db.set_feed_event_eater_mode(peanut["id"], "source", fed_at + timedelta(hours=2), "admin")
        self.assertEqual(db.get_feed_events(fed_at, "peanut")[0]["eaters"], ["peanut"])
        audit_count = db._conn.execute(
            "SELECT COUNT(*) FROM feed_event_eater_audit WHERE feed_event_id = ?",
            (peanut["id"],),
        ).fetchone()[0]
        self.assertEqual(audit_count, 2)

    def test_old_events_survive_video_retention_and_migration(self):
        fed_at = datetime(2026, 12, 1, 12, 0, tzinfo=HK)
        db.add_feed_event(fed_at, pet_id="peanut")
        event = db.get_feed_events(fed_at, "peanut")[0]
        db.set_feed_event_clip(fed_at, "peanut/clip.mp4", fed_at, "peanut")
        db.set_feed_event_eater_mode(event["id"], "other", fed_at + timedelta(days=10), "admin")
        db.prune_feed_events(fed_at + timedelta(days=7))
        saved = db.list_feed_events_for_admin("peanut")[0]
        self.assertEqual(saved["clip"], None)
        self.assertEqual(saved["eaters"], ["roll_roll"])

        db._conn.close()
        db._conn = None
        db.init_db(self.db_path)
        self.assertEqual(db.list_feed_events_for_admin("peanut")[0]["eaters"], ["roll_roll"])

    def test_rejects_invalid_updates_without_touching_event(self):
        fed_at = datetime(2026, 12, 21, 12, 0, tzinfo=HK)
        db.add_feed_event(fed_at)
        event = db.get_feed_events(fed_at)[0]
        for event_id, mode in ((True, "both"), (event["id"], "neither"), (0, "other")):
            with self.assertRaises(ValueError):
                db.set_feed_event_eater_mode(event_id, mode, fed_at, "admin")
        self.assertIsNone(db.set_feed_event_eater_mode(9999, "both", fed_at, "admin"))
        self.assertEqual(db.get_feed_events(fed_at)[0]["eater_mode"], "source")

    def test_explicit_eaters_and_default_basis_preserve_feeder_and_cooldown(self):
        fed_at = datetime(2026, 12, 24, 9, 0, tzinfo=HK)
        db.record_feed(fed_at, "visitor", 1, pet_id="peanut")
        db.add_feed_event(fed_at, pet_id="peanut")
        event = db.get_feed_events(fed_at, "peanut")[0]
        self.assertEqual((event["eaters"], event["eater_basis"]), (["peanut"], "default"))
        changed = db.set_feed_event_eaters(event["id"], ["roll_roll"], fed_at, "admin")
        self.assertEqual((changed["eaters"], changed["eater_basis"]), (["roll_roll"], "admin"))
        self.assertEqual(changed["pet_id"], "peanut")
        self.assertEqual(db.get_last_fed_at("peanut"), fed_at)
        self.assertIsNone(db.get_last_fed_at())
        both = db.set_feed_event_eaters(event["id"], ["roll_roll", "peanut"], fed_at, "admin")
        self.assertEqual(set(both["eaters"]), {"roll_roll", "peanut"})
        self.assertEqual(db._conn.execute(
            "SELECT COUNT(*) FROM feed_event_eater_change WHERE feed_event_id = ?", (event["id"],)
        ).fetchone()[0], 2)
        restored = db.set_feed_event_eaters(event["id"], ["peanut"], fed_at, "admin", True)
        self.assertEqual((restored["eaters"], restored["eater_basis"]), (["peanut"], "default"))

    def test_legacy_migration_is_repeatable_and_preserves_corrected_other(self):
        fed_at = datetime(2026, 12, 24, 9, 0, tzinfo=HK)
        for mode in ("source", "other", "both"):
            db.add_feed_event(fed_at, pet_id="peanut")
            event_id = db.get_feed_events(fed_at, "peanut")[0]["id"]
            db._conn.execute("DELETE FROM feed_event_eater WHERE feed_event_id = ?", (event_id,))
            db._conn.execute("UPDATE feed_event SET eater_mode = ?, eater_updated_at = ? WHERE id = ?",
                             (mode, fed_at.isoformat(), event_id))
        db._conn.commit()
        db._conn.close()
        db._conn = None
        db.init_db(self.db_path)
        events = db.get_feed_events(fed_at, "peanut")
        self.assertEqual([set(e["eaters"]) for e in events],
                         [{"peanut", "roll_roll"}, {"roll_roll"}, {"peanut"}])
        self.assertEqual([e["eater_basis"] for e in events], ["admin", "admin", "default"])
        before = db._conn.execute("SELECT COUNT(*) FROM feed_event_eater").fetchone()[0]
        db._conn.close()
        db._conn = None
        db.init_db(self.db_path)
        self.assertEqual(db._conn.execute("SELECT COUNT(*) FROM feed_event_eater").fetchone()[0], before)


if __name__ == "__main__":
    unittest.main()
