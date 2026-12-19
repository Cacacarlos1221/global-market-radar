import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.curate_data import materialize_day
from scripts.pipeline import dump_json, with_supplements
from scripts.render import render_report


class DisputedReturnsTest(unittest.TestCase):
    def test_asof_curation_and_report(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            conf = root / "config/instruments.json"
            dump_json(conf, {"assets": []})
            def quote(key, symbol, price, market="2026-12-11", reference="2026-12-10"):
                return dict(key=key, label=key, symbol=symbol, source="vendor", category="macro",
                            status="ok", value=price, value_kind="daily_bar", market_date=market,
                            observed_at_utc=market+"T05:00:00Z", reference_date=reference,
                            reference_close=3743.7, change_pct=.39)
            def save(day, quotes, capture=None):
                path = root / "data/daily/2026/12" / (day + ".json")
                dump_json(path, {"report_date": day, "collected_at_utc": capture or day+"T09:00:00Z",
                                 "quotes": quotes})
                return path
            historical = save("2026-12-12", [quote("GOLD", "GC=F", 3753.4),
                                              quote("DXY", "DX", 105.5)])
            save("2026-12-13", [quote("GOLD", "GC=F", 3743.7), quote("DXY", "DX", 105.501)])
            save("2026-12-14", [quote("OTHER", "OTHER", 100),
                                quote("BRENT", "BZ=F", 84.61)])
            current = save("2026-12-19", [
                quote("GOLD", "GC=F", 3758.3, "2026-12-19", "2026-12-11"),
                {**quote("DXY", "DX", 106, "2026-12-19", "2026-12-11"), "reference_close": 105.5},
                {**quote("OTHER", "OTHER", 110, "2026-12-19", "2026-12-11"), "reference_close": 100},
                {**quote("BRENT", "BZ=F", 81.74, "2026-12-19", "2026-12-11"), "reference_close": 84.78},
                quote("CARRY", "GC=F", 3743.7),
            ])
            save("2026-12-20", [quote("OTHER", "OTHER", 90)])
            historical_before = historical.read_bytes()
            raw_before = current.read_bytes()
            quotes = {q["key"]: q for q in materialize_day(current, root)["quotes"]}
            self.assertEqual(quotes["GOLD"]["quality_flags"], ["conflicting_reference_close"])
            self.assertEqual(quotes["CARRY"]["quality_flags"], ["conflicting_daily_bar"])
            self.assertFalse(quotes["GOLD"]["usable_for_return_analysis"])
            self.assertTrue(quotes["GOLD"]["usable_for_price_analysis"])
            self.assertEqual(quotes["GOLD"]["change_pct"], .39)
            self.assertEqual(quotes["BRENT"]["quality_flags"], ["reference_close_differs_from_prior_bar"])
            self.assertFalse(quotes["BRENT"]["usable_for_return_analysis"])
            self.assertEqual(quotes["BRENT"]["reference_close"], 84.78)
            self.assertTrue(quotes["DXY"]["usable_for_return_analysis"])  # Rounding only.
            self.assertTrue(quotes["OTHER"]["usable_for_return_analysis"])  # No future leak.
            self.assertTrue(materialize_day(historical, root)["quotes"][0]["usable_for_return_analysis"])
            unchanged = json.loads(raw_before)
            page = render_report(with_supplements(unchanged, root))
            self.assertIn("<td>GOLD</td><td>3,758.3000</td><td>待核实</td>", page)
            self.assertIn("GOLD、BRENT、CARRY的涨跌幅待核实", page)
            self.assertIn("先前值也可能是暂定报价", page)
            self.assertEqual(unchanged, json.loads(raw_before))
            self.assertEqual(current.read_bytes(), raw_before)
            self.assertEqual(historical.read_bytes(), historical_before)
