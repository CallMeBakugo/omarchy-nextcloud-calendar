import os
from datetime import date
from pathlib import Path
import re
import sys
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from nextcloud import CalendarError, day_rows, endpoint, server_url


class CalendarTests(unittest.TestCase):
    def rows(self, *properties):
        ics = "\r\n".join(("BEGIN:VCALENDAR", "VERSION:2.0", "BEGIN:VEVENT", "UID:test", *properties,
                          "END:VEVENT", "END:VCALENDAR"))
        return list(day_rows(ics, "Home", date(2026, 11, 1), date(2026, 12, 1)))

    def test_dates(self):
        rows = self.rows("DTSTART;VALUE=DATE:20261103", "DTEND;VALUE=DATE:20261105")
        self.assertEqual([d for d, _ in rows], ["2026-11-03", "2026-11-04"])
        self.assertIsNone(rows[0][1]["start"])
        self.assertFalse(self.rows("DTSTART:20261103T120000Z", "STATUS:CANCELLED"))

    def test_local_midnight_and_overnight(self):
        os.environ["TZ"] = "America/New_York"
        time.tzset()
        rows = self.rows("DTSTART:20261103T043000Z", "DTEND:20261103T050000Z")
        self.assertEqual([d for d, _ in rows], ["2026-11-02"])
        rows = self.rows("DTSTART:20261103T043000Z", "DTEND:20261103T051000Z")
        self.assertEqual([r["continued"] for _, r in rows], [False, True])

    def test_untrusted_text_is_literal(self):
        markup = '<img src="https://example.invalid/a">'
        self.assertEqual(self.rows("DTSTART;VALUE=DATE:20261103", "SUMMARY:" + markup)[0][1]["title"], markup)
        qml = (ROOT / "Agenda.qml").read_text()
        for field in ("title", "calendar"):
            block = re.search(r'Text\s*\{[^{}]*text: eventRow\.modelData\.' + field + r'\b[^{}]*\}', qml)
            self.assertIsNotNone(block)
            self.assertIn("textFormat: Text.PlainText", block.group())
        self.assertNotRegex(qml, r"tooltipText:.*modelData")

    def test_urls(self):
        for url in ("//elsewhere.invalid/", "http://cloud.example.invalid/", "https://cloud.example.invalid@elsewhere.invalid/"):
            with self.assertRaises(CalendarError):
                endpoint("https://cloud.example.invalid", url)

    def test_server_configuration(self):
        self.assertEqual(server_url("https://cloud.example.invalid:8443/nextcloud/"),
                         "https://cloud.example.invalid:8443/nextcloud")
        for value in ("", "http://example.invalid", "https://user:password@example.invalid",
                      "https://example.invalid?token=example", "https://example.invalid:bad",
                      "https://example.invalid/#anchor"):
            with self.assertRaises(CalendarError):
                server_url(value)

    def test_pair_and_discovery_use_the_configured_subdirectory(self):
        from unittest.mock import patch
        import json
        import nextcloud

        server = "https://calendar.example.invalid:8443/nextcloud"
        flow = {"poll": {"endpoint": "login/poll", "token": "sample"}, "login": "login/flow"}
        reply = {"server": server, "loginName": "example", "appPassword": "fixture"}
        with patch.object(nextcloud, "request", side_effect=[json.dumps(flow), json.dumps(reply)]) as req, \
             patch.object(nextcloud, "open_browser") as browser, patch.object(nextcloud, "secret") as keyring, \
             patch("time.sleep"):
            self.assertEqual(nextcloud.pair(server), {"status": "ok"})
            self.assertEqual([call.args[0] for call in req.call_args_list],
                             [server + "/index.php/login/v2", server + "/login/poll"])
            browser.assert_called_once_with(server + "/login/flow")
            keyring.assert_called_once_with(server, "store", json.dumps(["example", "fixture"]))

        dav = nextcloud.Dav(server, "example", "fixture")
        with patch.object(dav, "linked", side_effect=[server + "/principal/", server + "/home/"]) as linked, \
             patch.object(dav, "props", return_value=[]):
            self.assertEqual(dav.calendars(), {})
            self.assertEqual(linked.call_args_list[0].args[0], server + "/remote.php/dav/")
