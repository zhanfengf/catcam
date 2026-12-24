import shutil
import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

from app import db, highlights, recorder

START = datetime(2026, 12, 20, tzinfo=ZoneInfo("Asia/Hong_Kong"))


class WeeklyTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        db.init_db(str(root / "events.db"))
        self.addCleanup(self.close_db)
        settings = SimpleNamespace(recordings_dir=root / "clips", highlights_dir=root / "highlights")
        for module in [highlights, recorder]:
            mock = patch.object(module, "get_settings", return_value=settings)
            mock.start()
            self.addCleanup(mock.stop)

    def close_db(self):
        db._conn.close()
        db._conn = None

    def add(self, pet, day, hour, eaters=None, data=b"clip"):
        stamp = START + timedelta(days=day, hours=hour)
        path = recorder.recordings_dir(pet) / (stamp.strftime(recorder.FILENAME_FMT) + ".mp4")
        db.add_feed_event(stamp, pet_id=pet)
        if data is not None:
            path.write_bytes(data)
            db.set_feed_event_clip(stamp, path.relative_to(recorder.recordings_dir()).as_posix(), stamp, pet)
        if eaters:
            event = db.get_feed_events(stamp, pet)[0]
            db.set_feed_event_eaters(event["id"], eaters, stamp, None)
        return path

    async def chosen(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(highlights, "_ffmpeg", return_value=1):
            clips = await highlights._select_clips(START, Path(tmp))
            return [path.read_bytes() for path, _ in clips]

    async def test_order_first_per_pet_bounds_missing_days_and_privacy(self):
        self.add("peanut", -1, 23)
        self.add("peanut", 0, 6, data=None)
        self.add("peanut", 0, 12, data=b"noon")
        self.add("peanut", 0, 15)
        self.add("roll_roll", 0, 8, data=b"morning")
        self.add("peanut", 6, 0, data=b"midnight")
        self.add("roll_roll", 6, 23, data=b"last")
        self.add("roll_roll", 7, 0)
        self.assertEqual(await self.chosen(), [b"morning", b"noon", b"midnight", b"last"])

    async def test_correction_and_shared_clip(self):
        self.add("peanut", 0, 6, ["roll_roll"], b"corrected")
        self.add("roll_roll", 0, 7)
        self.add("peanut", 0, 9, data=b"peanut")
        self.add("roll_roll", 1, 7, ["roll_roll", "peanut"], b"shared")
        self.add("peanut", 1, 12)
        self.assertEqual(await self.chosen(), [b"corrected", b"peanut", b"shared"])

    async def test_full_week_same_times(self):
        for day in range(7):
            for pet in ("peanut", "roll_roll"):
                self.add(pet, day, 7)
                self.add(pet, day, 8)
        self.assertEqual(len(await self.chosen()), 14)

    async def test_no_output_on_empty_or_partial(self):
        self.assertIsNone(await highlights.compile_week(START))
        self.add("peanut", 0, 8)
        with patch.object(highlights, "_ffmpeg", side_effect=[4, 2]):
            self.assertIsNone(await highlights.compile_week(START))
        self.assertEqual(list(highlights.highlights_dir().iterdir()), [])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "requires FFmpeg")
    async def test_real_concat_mixed_frame_rates_and_corruption(self):
        self.add("peanut", 0, 6, data=b"broken")
        self.add("roll_roll", 0, 5).unlink()
        for pet, hour, fps, color in [("roll_roll", 7, "55/2", "red"), ("peanut", 12, "25", "blue")]:
            path = self.add(pet, 0, hour)
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                            f"color={color}:s=160x100:r={fps}:d=2", "-c:v", "libx264",
                            "-video_track_timescale", "90000", str(path)], check=True)
        dest = await highlights.compile_week(START)
        self.assertEqual(dest.name, "highlight_2026-12-20_to_2026-12-26.mp4")
        result = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", str(dest)])
        self.assertAlmostEqual(float(result), 4, delta=.1)
        pixels = subprocess.check_output(["ffmpeg", "-v", "error", "-xerror", "-i", str(dest),
                                          "-vf", "scale=1:1", "-fps_mode", "passthrough",
                                          "-pix_fmt", "rgb24", "-f", "rawvideo", "-"])
        self.assertEqual(len(pixels), 105 * 3)
        self.assertGreater(pixels[0], pixels[2])
        self.assertLess(pixels[-3], pixels[-1])
        self.assertIsNone(await highlights.compile_week(START))
