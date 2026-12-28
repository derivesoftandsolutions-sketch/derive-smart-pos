from datetime import datetime, timedelta

from django.test import SimpleTestCase

from dsp_counters.core import RuleError, clean_base_url, clean_name, device_label, digest, lowest_free_number, pairing_end, status_of

NOW = datetime(2026, 11, 24, 15, 0, 0)


class RuleTests(SimpleTestCase):
    def test_numbers_fill_the_gaps(self):
        self.assertEqual(lowest_free_number(set()), 1)
        self.assertEqual(lowest_free_number({1, 2, 4}), 3)

    def test_names_and_address(self):
        self.assertEqual(clean_name("  Counter   1 "), "Counter 1")
        for bad in ("", "  ", "x" * 41, 5, None):
            with self.assertRaises(RuleError):
                clean_name(bad)
        self.assertEqual(clean_base_url("http://192.168.1.20:3010/"), "http://192.168.1.20:3010")
        self.assertEqual(clean_base_url(""), "")
        for bad in ("192.168.1.20", "ftp://x", "http://a b", "javascript:alert(1)"):
            with self.assertRaises(RuleError):
                clean_base_url(bad)

    def test_pairing_lasts_until_midnight_unless_daily(self):
        self.assertIsNone(pairing_end(True, NOW))
        self.assertEqual(pairing_end(False, NOW), datetime(2026, 11, 25, 0, 0))

    def test_status(self):
        kw = dict(paired=True, expired=False, last_bill=None, now=NOW)
        self.assertEqual(status_of(**{**kw, "paired": False}, last_seen=None), "not_connected")
        self.assertEqual(status_of(**{**kw, "expired": True}, last_seen=NOW), "expired")
        self.assertEqual(status_of(**kw, last_seen=None), "offline")
        self.assertEqual(status_of(**kw, last_seen=NOW - timedelta(seconds=120)), "offline")
        self.assertEqual(status_of(**kw, last_seen=NOW - timedelta(seconds=10)), "online")
        self.assertEqual(status_of(**{**kw, "last_bill": NOW - timedelta(minutes=1)}, last_seen=NOW), "billing")
        self.assertEqual(status_of(**{**kw, "last_bill": NOW - timedelta(minutes=30)}, last_seen=NOW), "online")

    def test_device_label_and_hash(self):
        self.assertEqual(device_label("Mozilla/5.0 (Linux; Android 13; SM-T500) AppleWebKit Chrome/120 Safari/537"), "Android tablet · Chrome")
        self.assertEqual(device_label("Mozilla/5.0 (iPhone; CPU iPhone OS 17) Safari/605"), "iPhone · Safari")
        self.assertEqual(device_label(""), "Device")
        self.assertEqual(len(digest("x")), 64)
