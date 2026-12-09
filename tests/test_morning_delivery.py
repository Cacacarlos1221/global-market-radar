import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from scripts.morning_delivery import inspect, path_for

class MorningDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.day = "2026-12-09"
    def put(self, folder):
        p = path_for(self.root, folder, self.day)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"report_date": self.day}), encoding="utf-8")
    def check(self, hour, minute, published=False, forecast="MISSING"):
        report = {"report_published": published, "errors": [], "report_status": "COMPLETE" if published else "FAILED",
                  "forecast_state": forecast, "forecast_eligible_for_scoring": forecast == "FROZEN"}
        with patch("scripts.morning_delivery.audit", return_value=report):
            return inspect(self.day, self.root, datetime(2026,12,9,hour,minute,tzinfo=timezone.utc))
    def test_wait_for_facts_before_deadline(self):
        r = self.check(0,12)
        self.assertEqual(r["stage"], "WAITING_FACTS")
        self.assertFalse(r["report_deadline_missed"])
    def test_wait_for_research_after_deadline(self):
        self.put("daily")
        r = self.check(1,5)
        self.assertEqual(r["stage"], "WAITING_RESEARCH")
        self.assertTrue(r["report_deadline_missed"])
        self.assertTrue(r["snapshot_sha256"])
        self.assertIsNone(r["analysis_sha256"])
    def test_ready_without_freeze_is_separate(self):
        self.put("daily")
        self.put("analysis")
        r = self.check(1,35,True)
        self.assertEqual(r["stage"], "REPOSITORY_READY")
        self.assertFalse(r["report_deadline_missed"])
        self.assertTrue(r["freeze_deadline_missed"])
    def test_ready_and_frozen(self):
        self.put("daily")
        self.put("analysis")
        self.put("forecasts")
        r = self.check(1,35,True,"FROZEN")
        self.assertFalse(r["report_deadline_missed"])
        self.assertFalse(r["freeze_deadline_missed"])
        self.assertFalse(r["pages_http_verified"])
    def test_release_pending(self):
        self.put("daily")
        self.put("analysis")
        self.assertEqual(self.check(0,45)["stage"],"WAITING_RELEASE")
    def test_invalid_input(self):
        with patch("scripts.morning_delivery.audit", side_effect=ValueError("bad timestamp")):
            r=inspect(self.day,self.root,datetime(2026,12,9,0,45,tzinfo=timezone.utc))
        self.assertEqual(r["stage"],"INVALID_INPUT")
