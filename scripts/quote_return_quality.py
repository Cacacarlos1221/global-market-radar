"""Flag disputed provider bars without correcting source prices."""
import json
import math
from datetime import date, datetime, timedelta

START_REPORT_DATE = "2026-12-16"  # Do not reclassify already published reports.
RETURN_CONFLICT = {
    "conflicting_daily_bar": "同一日线报价冲突",
    "conflicting_reference_close": "参考收盘价存在冲突",
}


def timestamp(value):
    try:
        ts = datetime.fromisoformat(value)
        return ts if ts.tzinfo is not None else None
    except (TypeError, ValueError):
        return None


def flag_disputed_returns(data, root):
    if data["report_date"] < START_REPORT_DATE:
        return data
    cutoff = timestamp(data.get("collected_at_utc"))
    if cutoff is None:
        return data
    day = date.fromisoformat(data["report_date"])
    bars = {}
    for offset in range(15):
        prior = (day - timedelta(days=offset)).isoformat()
        path = root / "data/daily" / prior[:4] / prior[5:7] / (prior + ".json")
        if not path.is_file():
            continue
        snapshot = json.loads(path.read_text(encoding="utf-8"))
        collected = timestamp(snapshot.get("collected_at_utc"))
        if collected is None or collected > cutoff:
            continue
        for q in snapshot.get("quotes", []):
            identity = (q.get("source"), q.get("symbol"), q.get("market_date"))
            observed = timestamp(q.get("observed_at_utc"))
            price = q.get("value")
            if (q.get("value_kind") not in ("daily_bar", "daily_close") or q.get("status") != "ok"
                    or not all(identity) or observed is None or observed > collected
                    or not isinstance(price, (int, float)) or isinstance(price, bool)
                    or not math.isfinite(price) or price <= 0):
                continue
            bars.setdefault((*identity, q["value_kind"], observed), []).append(price)
    # Ignore differences within one basis point of price (for example rounding).
    conflicts = {bar for bar, values in bars.items() if max(values) / min(values) > 1.0001}
    disputed_dates = {bar[:3] for bar in conflicts}
    for q in data["quotes"]:
        identity = (q.get("source"), q.get("symbol"))
        bar = (*identity, q.get("market_date"), q.get("value_kind"),
               timestamp(q.get("observed_at_utc")))
        flags = []
        if bar in conflicts:
            flags.append("conflicting_daily_bar")
        if (*identity, q.get("reference_date")) in disputed_dates:
            flags.append("conflicting_reference_close")
        if flags:
            q["quality_flags"] = list(dict.fromkeys([*q.get("quality_flags", []), *flags]))
            q["usable_for_return_analysis"] = False
    return data
