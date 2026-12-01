import unittest
from bin_schedule import parse_dates, build_calendar, validate_upcoming, should_run
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json

class CalendarTests(unittest.TestCase):
    def test_deduplicate_and_reminders(self):
        response = {"results": [
            {"bin_name": "Grey Bin (Non-Recyclable)", "nextcollection": "Tuesday 10 November 2026",
             "futurecollections": ["Tuesday 10 November 2026", "Tuesday 24 November 2026"]},
            {"bin_name": "Brown Bin (Recycling)", "nextcollection": "Tuesday 10 November 2026",
             "futurecollections": []},
        ]}
        events = parse_dates(response)
        self.assertEqual(len(events), 3)
        calendar = build_calendar(events, stamp="20261107T000000Z")
        self.assertEqual(calendar.count("BEGIN:VEVENT"), 5)
        self.assertIn("DTSTART;VALUE=DATE:20261110", calendar)
        self.assertIn("DTSTART;TZID=Europe/London:20261109T180000", calendar)
        self.assertIn("SUMMARY:Put bins out: Brown Bin\\, Grey Bin", calendar)
        self.assertEqual(calendar, build_calendar(events, stamp="20261107T000000Z"))

    def test_stale_source_rejected(self):
        today = date(2026, 12, 1)
        with self.assertRaises(ValueError):
            validate_upcoming([("Waste", today)], today)
        with self.assertRaises(ValueError):
            validate_upcoming([("Waste", date(2026, 11, 30))], today)
        upcoming = [("Waste", date(2026, 12, 8))]
        self.assertEqual(validate_upcoming(upcoming, today), upcoming)

    def test_retry_next_day_without_waiting_21_days(self):
        with TemporaryDirectory() as directory:
            state = Path(directory) / "state.json"
            out = Path(directory) / "calendar.ics"
            state.write_text(json.dumps({"last_success": "2026-11-30"}))
            out.write_text("calendar")
            with patch("bin_schedule.STATE", state), patch("bin_schedule.OUT", out):
                self.assertTrue(should_run(date(2026, 12, 1)))
                self.assertFalse(should_run(date(2026, 11, 30)))
                self.assertTrue(should_run(date(2026, 11, 30), force=True))

    def test_empty_or_invalid_fails_safe(self):
        with self.assertRaises(ValueError):
            parse_dates({"results": []})
        with self.assertRaises(ValueError):
            parse_dates({"results": [{"bin_name": "Grey", "nextcollection": "invalid"}]})

if __name__ == "__main__":
    unittest.main()
