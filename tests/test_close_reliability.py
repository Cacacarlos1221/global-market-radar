import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from scripts.close_review import BJ, collect_close, data_path, json_api, resolve_collection_day
from scripts.close_preflight import inspect as inspect_close_preflight


class TestCloseRecoveryReliability(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        config = self.root / "config/sector_watchlist.json"
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({"schema_version":"1.0","tracks":[]}), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_delayed_schedule_resolves_latest_pending_request_across_midnight(self):
        day = "2026-12-18"
        request = data_path(self.root, "close_requests", day)
        request.parent.mkdir(parents=True)
        request.write_text(json.dumps({"report_date":day}), encoding="utf-8")
        now = datetime(2026, 12, 19, 2, 10, tzinfo=BJ)
        self.assertEqual(resolve_collection_day(self.root, now), day)

    def test_late_collection_requires_explicit_flag_and_dated_anchor(self):
        day = "2026-12-18"
        now = datetime(2026, 12, 19, 2, 10, tzinfo=BJ)
        self.assertEqual(collect_close(day, self.root, now), "not_collection_window")
        request = data_path(self.root, "close_requests", day)
        request.parent.mkdir(parents=True)
        request.write_text(json.dumps({"report_date":day}), encoding="utf-8")
        quote = {"status":"ok","market_date":day,"close":100.0,"reference_close":99.0,
                 "change_pct":1.0101,"value_kind":"daily_close","source":"mock"}
        with patch("scripts.close_review.safe_bar", return_value=quote), \
             patch("scripts.close_review.list_sectors", return_value=[]), \
             patch("scripts.close_review.collect_news_clues", return_value=[]):
            result = collect_close(day, self.root, now, allow_late_recovery=True)
        self.assertEqual(result, "collected")
        saved = json.loads(data_path(self.root, "close", day).read_text(encoding="utf-8"))
        self.assertEqual(saved["market_date"], day)

    def test_kline_endpoint_fails_over_across_hosts(self):
        payload = {"data":{"klines":["2026-12-17,99,99","2026-12-18,100,100"]}}
        called = []
        def fake_read(url, timeout):
            called.append(url)
            if len(called) < 3:
                raise OSError("Remote end closed connection without response")
            return json.dumps(payload).encode()
        with patch("scripts.close_review.read_url", side_effect=fake_read), \
             patch("scripts.close_review.time.sleep"):
            result = json_api("stock/kline/get", {"secid":"1.000300","end":"20261218"})
        self.assertEqual(result, payload["data"])
        self.assertEqual(len(called), 3)
        self.assertIn("push2his.eastmoney.com", called[0])
        self.assertIn("push2.eastmoney.com", called[1])
        self.assertIn("push2delay.eastmoney.com", called[2])

    def test_board_quote_circuit_breaker_persists_price_free_diagnostic(self):
        day = "2026-12-18"
        now = datetime(2026, 12, 18, 15, 40, tzinfo=BJ)
        boards = [{"code":f"BK{i:04d}","name":f"测试板块{i}","kind":"industry",
                   "change_pct_indicative":10-i/100} for i in range(300)]
        calls = []
        def unavailable(secid, day, warnings, label):
            calls.append(secid)
            return {"status":"unavailable","market_date":None,"change_pct":None}
        with patch("scripts.close_review.safe_bar", side_effect=unavailable), \
             patch("scripts.close_review.yahoo_benchmark_fallback", return_value={"status":"unavailable","market_date":None,"change_pct":None}), \
             patch("scripts.close_review.list_sectors", side_effect=lambda kind, warnings: boards), \
             patch("scripts.close_review.time.sleep"):
            result = collect_close(day, self.root, now)
        self.assertTrue(result.startswith("no_same_day_close_data:"))
        board_calls = [x for x in calls if x.startswith("90.")]
        self.assertLessEqual(len(board_calls), 3)
        diagnostic = data_path(self.root, "close_diagnostics", day)
        self.assertTrue(diagnostic.exists())
        saved = json.loads(diagnostic.read_text(encoding="utf-8"))
        self.assertEqual(saved["latest_status"], "no_same_day_close_data")
        self.assertEqual(saved["attempts"][-1]["observed_close_instruments"], 0)
        self.assertNotIn("close", saved["attempts"][-1])

    def test_missing_forecast_does_not_skip_close_fallback_preflight(self):
        reference_day = "2026-12-17"
        target_day = "2026-12-18"
        raw_path = data_path(self.root, "close", reference_day)
        raw_path.parent.mkdir(parents=True)
        raw = {"schema_version":"1.1","report_date":reference_day,"market_date":reference_day,
               "captured_at_utc":"2026-12-17T08:00:00+00:00","source":"mock",
               "benchmark":{"name":"沪深300","quote":{"status":"ok","market_date":reference_day,
                   "close":100.0,"reference_close":99.0,"change_pct":1.0101,"value_kind":"daily_close"}},
               "forecast_sha256":None,"predicted_groups":[],"hot_sectors":[],"warnings":[]}
        raw_path.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
        result = inspect_close_preflight(target_day, self.root)
        self.assertTrue(result["preflight_ok"])
        self.assertEqual(result["forecast_state"], "MISSING")
        self.assertEqual(result["facts_only_smoke"], "DEGRADED_published")
        self.assertEqual(result["preflight_status"], "DEGRADED")


if __name__ == "__main__":
    unittest.main()
