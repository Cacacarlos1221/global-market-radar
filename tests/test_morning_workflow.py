"""Static contract checks: no future edit can quietly remove the morning fallbacks."""
import unittest
import json
import tempfile
from scripts.pipeline import with_supplements
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class MorningWorkflowContractTests(unittest.TestCase):
    def test_daily_uses_early_collection_and_recovery_windows(self):
        s = (ROOT / ".github/workflows/daily.yml").read_text(encoding="utf-8")
        for cron in ("5 0 * * *", "15 0 * * *", "35 0 * * *", "5 1 * * *"):
            self.assertIn("cron: '" + cron + "'", s)
        for trigger in ("data/analysis/**", "data/requests/**"):
            self.assertIn(trigger, s)

    def test_freeze_analysis_and_release_checks_are_paired(self):
        s = (ROOT / ".github/workflows/daily.yml").read_text(encoding="utf-8")
        self.assertIn("python -m scripts.close_review --freeze-only", s)
        self.assertIn("python -m scripts.pipeline --collect-only", s)
        self.assertIn("python -m scripts.backfill_missing --date", s)
        self.assertIn("python -m scripts.pipeline --render-only", s)
        self.assertLess(s.index("python -m scripts.backfill_missing --date"),
                        s.index("python -m scripts.pipeline --render-only"))
        self.assertIn("python -m scripts.release_check --date", s)
        self.assertIn("python -m scripts.morning_audit --date", s)
        self.assertLess(s.index("python -m scripts.close_review --freeze-only"),
                        s.index("python -m scripts.release_check --date"))

    def test_actual_clock_guards_and_same_session_recovery(self):
        daily = (ROOT / ".github/workflows/daily.yml").read_text(encoding="utf-8")
        preflight = (ROOT / ".github/workflows/close_preflight.yml").read_text(encoding="utf-8")
        self.assertIn('"$HOUR" < "0615"', daily)
        self.assertIn('"$HOUR" < "0920"', preflight)
        self.assertLess(daily.index("python -m scripts.recover_us_close"), daily.index("python -m scripts.close_review --freeze-only"))
        self.assertIn("daily_bar_live", daily)

    def test_us_close_overlay_rejects_early_or_unproven_corrections(self):
        day = "2026-12-02"
        raw = {"report_date":day, "quotes":[{"key":"NASDAQ","category":"us_index","status":"ok","value_kind":"daily_bar_live","market_date":"2026-12-01","value":100}]}
        url = "https://example.com/close"
        q = dict(raw["quotes"][0], value_kind="daily_close", value=101, source_url=url)
        record = {"report_date":day,"kind":"source_correction","collected_at_utc":"2026-12-01T21:05:00Z","source_url":url,"quote":q}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root / "data/supplements/2026/12/2026-12-02/NASDAQ.json"
            p.parent.mkdir(parents=True)
            p.write_text(json.dumps(record), encoding="utf-8")
            result = with_supplements(raw, root)
            self.assertEqual(result["quotes"][0]["value"], 101)
            self.assertEqual(raw["quotes"][0]["value"], 100)
            record["collected_at_utc"] = "2026-12-01T20:00:00Z"
            p.write_text(json.dumps(record), encoding="utf-8")
            with self.assertRaises(ValueError):
                with_supplements(raw, root)
            record["collected_at_utc"] = "2026-12-01T21:05:00Z"
            raw["quotes"][0]["value_kind"] = "daily_close"
            p.write_text(json.dumps(record), encoding="utf-8")
            with self.assertRaises(ValueError):
                with_supplements(raw, root)

    def test_source_pipeline_never_claims_auto_ai_analysis(self):
        s = (ROOT / "scripts/pipeline.py").read_text(encoding="utf-8")
        self.assertIn("if out.exists():", s)
        self.assertIn("raise FileExistsError(", s)

if __name__ == "__main__":
    unittest.main()
