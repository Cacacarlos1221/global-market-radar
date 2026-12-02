"""Repair prematurely captured US index bars without altering sealed raw data."""
import argparse
import json
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from urllib.parse import quote
from .pipeline import ROOT, dump_json
from .sources import collect_quotes

def recover(day, root=ROOT):
    now = datetime.now(timezone.utc)
    bj = now.astimezone(ZoneInfo("Asia/Shanghai"))
    if bj.date().isoformat() != day or not (615 <= bj.hour * 100 + bj.minute < 930):
        print("SKIP: outside same-day preopen repair window")
        return
    parts = (day[:4], day[5:7], day + ".json")
    if root.joinpath("data/forecasts", *parts).exists() or root.joinpath("data/analysis", *parts).exists():
        print("SKIP: existing analysis or forecast; preserve as-of consistency")
        return
    raw = json.loads(root.joinpath("data/daily", *parts).read_text(encoding="utf-8"))
    config = json.loads((root / "config/instruments.json").read_text(encoding="utf-8"))
    old = {q["key"]: q for q in raw["quotes"]}
    folder = root / "data/supplements" / day[:4] / day[5:7] / day
    for asset in config["assets"]:
        key = asset["key"]
        prior = old.get(key, {})
        path = folder / (key + ".json")
        if asset["category"] != "us_index" or prior.get("value_kind") != "daily_bar_live" or path.exists():
            continue
        q = collect_quotes([asset])[0]
        captured = datetime.now(timezone.utc)
        ny = captured.astimezone(ZoneInfo("America/New_York"))
        if q.get("status") != "ok" or q.get("value_kind") != "daily_close" or q.get("market_date") != prior.get("market_date") or q.get("value") is None or q.get("reference_close") is None or not (ny.date().isoformat() > q["market_date"] or (ny.date().isoformat() == q["market_date"] and ny.hour >= 16)):
            print("PENDING: no verified completed close for " + key)
            continue
        if captured.astimezone(ZoneInfo("Asia/Shanghai")).hour * 100 + captured.astimezone(ZoneInfo("Asia/Shanghai")).minute >= 930:
            print("SKIP: preopen repair deadline reached")
            break
        url = "https://finance.yahoo.com/quote/" + quote(asset["symbol"], safe="") + "/history/"
        q["source_url"] = url
        dump_json(path, {"schema_version":"1.0", "kind":"source_correction", "report_date":day,
                         "asset_key":key, "base_snapshot_collected_at_utc":raw["collected_at_utc"],
                         "collected_at_utc":captured.isoformat(), "source_url":url, "quote":q,
                         "note":"Same-session US close collected after premature intraday snapshot"})
        print("RECOVERED_CLOSE", key, q["value"], q["market_date"])

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", required=True)
    recover(parser.parse_args().date)
