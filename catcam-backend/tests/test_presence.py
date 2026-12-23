import hashlib
import hmac
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from starlette.requests import Request

from app import main, presence


class PresenceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        presence._seen.clear()

    def tearDown(self):
        presence._seen.clear()

    async def test_same_browser_counts_once_and_expires_after_45_seconds(self):
        browser_a = "9b5c32a1-0ba1-4824-8e09-2787b6df1270"
        browser_b = "59548f85-cc82-4c1c-854a-fc06c9f32f12"
        clock = [100.0]
        with patch.object(presence, "time", SimpleNamespace(monotonic=lambda: clock[0])):
            presence.touch(browser_a)
            presence.touch(browser_a)  # Two tabs in one browser.
            presence.touch("invalid")
            self.assertEqual(presence.count(), 1)
            clock[0] = 110.0
            presence.touch(browser_b)
            clock[0] = 145.0
            self.assertEqual(presence.count(), 1)  # A expired, B remains.
            clock[0] = 155.0
            self.assertEqual(presence.count(), 0)

    async def test_only_signed_admin_request_can_read_count(self):
        presence.touch("9b5c32a1-0ba1-4824-8e09-2787b6df1270")
        token = "test-secret"
        timestamp = str(int(time.time()))
        signature = hmac.new(
            token.encode(), f"GET:/admin/online:{timestamp}".encode(), hashlib.sha256
        ).hexdigest()
        request = Request({"type": "http", "method": "GET", "path": "/admin/online",
            "headers": [(b"x-admin-timestamp", timestamp.encode()),
                        (b"x-admin-signature", signature.encode())]})
        unsigned = Request({"type": "http", "method": "GET", "path": "/admin/online",
                            "headers": []})
        settings = SimpleNamespace(admin_token=token, admin_sig_window_seconds=60)
        with patch.object(main, "get_settings", return_value=settings):
            self.assertEqual((await main.admin_online(request))["count"], 1)
            self.assertEqual((await main.admin_online(unsigned)).status_code, 403)
