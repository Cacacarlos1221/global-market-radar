import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.close_facts_fallback import factual_review
from scripts.close_render import render_close_report
from scripts.close_review import data_path, direction_hit, dump_json


class CloseBiasAliasesTest(unittest.TestCase):
    def test_direction_and_exclusions(self):
        for bias, move, expected in (
            ("bearish", -1, True), ("bearish", 1, False),
            ("bullish", 1, True), ("bullish", -1, False),
            ("negative", -1, True), ("positive", 1, True),
            ("bearish", 0, None), ("bullish", None, None),
            ("mixed", 1, None), ("watch", -1, None),
            ("neutral", 1, None), ("unknown", -1, None),
        ):
            with self.subTest(bias=bias, move=move):
                self.assertIs(direction_hit(bias, move), expected)

    def test_facts_and_html_count_direction_separately_from_scoring(self):
        day = "2026-12-11"
        groups = [
            {"sector": name, "bias": bias, "components": [], "direction_hit": None}
            for name, bias in [
                ("AI服务器", "bearish"), ("宽基指数", "bearish"), ("光通信", "bearish"),
                *[(f"观察{i}", "mixed") for i in range(5)],
                ("观察5", "watch"), ("观察6", "watch"),
            ]
        ]
        quote = {"status": "ok", "market_date": day, "change_pct": 1,
                 "close": 101, "reference_close": 100}
        raw = {"report_date": day, "market_date": day, "forecast_sha256": "fixture",
               "predicted_groups": groups, "benchmark": {"quote": quote}}
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            dump_json(data_path(root, "close", day), raw)
            facts = factual_review(day, root=root)
        self.assertIn("明确方向3组，严格可评分0组", facts["key_findings"][1]["finding"])
        page = render_close_report(raw, facts)
        self.assertIn('明确方向判断</div><div class="value">3</div>', page)
        self.assertIn("bias-tag bias-negative", page)
        self.assertEqual(groups[0]["bias"], "bearish")


if __name__ == "__main__":
    unittest.main()
