"""Durable morning job state. Never writes raw quotes, analysis or forecasts."""
import argparse
import hashlib
import json
import os
from datetime import datetime, time, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo
from .morning_audit import audit
from .pipeline import ROOT

BJ = ZoneInfo("Asia/Shanghai")

def path_for(root, folder, day):
    return root / "data" / folder / day[:4] / day[5:7] / (day + ".json")

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None

def inspect(day, root=ROOT, now=None):
    now = now or datetime.now(timezone.utc)
    local = now.astimezone(BJ)
    snapshot = path_for(root, "daily", day)
    analysis = path_for(root, "analysis", day)
    curated = path_for(root, "curated/daily", day)
    forecast = path_for(root, "forecasts", day)
    result = {"report_date": day, "checked_at_utc": now.isoformat(),
              "run_id": os.environ.get("GITHUB_RUN_ID"), "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
              "snapshot_sha256": sha(snapshot), "curated_sha256": sha(curated),
              "analysis_sha256": sha(analysis), "forecast_sha256": sha(forecast),
              "pages_http_verified": False}
    try:
        a = audit(day, root, now)
        result["audit"] = a
        if not snapshot.is_file():
            stage = "WAITING_FACTS"
        elif not analysis.is_file():
            stage = "WAITING_RESEARCH"
        elif not a["report_published"] or a["errors"]:
            stage = "WAITING_RELEASE"
        else:
            stage = "REPOSITORY_READY"
        result["stage"] = stage
        result["report_status"] = a["report_status"]
        result["forecast_state"] = a["forecast_state"]
        result["forecast_eligible_for_scoring"] = a["forecast_eligible_for_scoring"]
    except (ValueError, OSError, TypeError, KeyError) as exc:
        result.update(stage="INVALID_INPUT", report_status="FAILED",
                      error=str(exc)[:500], forecast_state="UNVERIFIED")
    result["report_deadline_missed"] = (local.date().isoformat() == day and
        local.time() >= time(9) and result["stage"] != "REPOSITORY_READY")
    result["freeze_deadline_missed"] = (local.date().isoformat() == day and
        local.weekday() < 5 and local.time() >= time(9,30) and
        result["forecast_state"] != "FROZEN")
    return result

def check_pages(result, root, day):
    """Compare public Pages bytes to the exact committed HTML, fail closed."""
    if result["stage"] != "REPOSITORY_READY":
        return
    base = "https://cacacarlos1221.github.io/global-market-radar/"
    checks = {}
    for key, rel in (("home", "index.html"), ("dated", f"reports/{day[:4]}/{day[5:7]}/{day}.html")):
        expected = sha(root / rel)
        try:
            req = Request(base + rel + "?gmr=" + str(int(datetime.now(timezone.utc).timestamp())),
                          headers={"User-Agent": "GMR delivery watchdog", "Cache-Control": "no-cache"})
            with urlopen(req, timeout=15) as response:
                body = response.read(4_000_001)
                if len(body) > 4_000_000:
                    raise ValueError("page exceeds verification limit")
                actual = hashlib.sha256(body).hexdigest()
                checks[key] = {"http": response.status, "expected_sha256": expected,
                               "actual_sha256": actual, "matches": response.status == 200 and actual == expected}
        except Exception as exc:
            checks[key] = {"matches": False, "error": str(exc)[:300]}
    result["pages_checks"] = checks
    result["pages_http_verified"] = all(x["matches"] for x in checks.values())

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--date", required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--enforce-deadline", action="store_true")
    p.add_argument("--check-pages", action="store_true")
    args = p.parse_args()
    result = inspect(args.date)
    if args.check_pages:
        check_pages(result, ROOT, args.date)
    result["delivery_status"] = ("FAILED" if result["stage"] != "REPOSITORY_READY" else
        "COMPLETE" if result["report_status"] == "COMPLETE" and result["pages_http_verified"] and
        (result["forecast_state"] == "FROZEN" or datetime.fromisoformat(args.date).weekday() >= 5) else "DEGRADED")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.enforce_deadline and (result["report_deadline_missed"] or result["freeze_deadline_missed"] or result["stage"] == "INVALID_INPUT"):
        raise SystemExit(1)

if __name__ == "__main__":
    main()
