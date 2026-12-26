"""Flag disputed provider bars without correcting source prices."""
import json
import math
from datetime import date, datetime, timedelta

START_REPORT_DATE = "2026-12-19"  # Do not reclassify already published reports.
RETURN_CONFLICT = {
    "conflicting_daily_bar": "同一日线报价冲突",
    "conflicting_reference_close": "参考收盘价存在冲突",
    "reference_close_differs_from_prior_bar": "参考收盘价与此前同日观测不一致（此前值可能为暂定值）",
}


def timestamp(value):
    try:
        ts = datetime.fromisoformat(value)
        return ts if ts.tzinfo is not None else None
    except (TypeError, ValueError):
        return None


def valid_price(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value > 0)


def materially_different(a, b):
    return max(a, b) / min(a, b) > 1.0001


def flag_disputed_returns(data, root):
    if data["report_date"] < START_REPORT_DATE:
        return data
    cutoff = timestamp(data.get("collected_at_utc"))
    if cutoff is None:
        return data
    day = date.fromisoformat(data["report_date"])
    bars = {}
    prior_bars = {}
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
                    or not valid_price(price)):
                continue
            bars.setdefault((*identity, q["value_kind"], observed), []).append(price)
            # The newest prior observation is a comparison, not a verified settlement.
            if collected < cutoff and (identity not in prior_bars or collected > prior_bars[identity][0]):
                prior_bars[identity] = (collected, price)
    # Ignore differences within one basis point of price (for example rounding).
    conflicts = {bar for bar, values in bars.items() if materially_different(max(values), min(values))}
    disputed_dates = {bar[:3] for bar in conflicts}
    for q in data["quotes"]:
        identity = (q.get("source"), q.get("symbol"))
        bar = (*identity, q.get("market_date"), q.get("value_kind"),
               timestamp(q.get("observed_at_utc")))
        flags = []
        if bar in conflicts:
            flags.append("conflicting_daily_bar")
        reference_key = (*identity, q.get("reference_date"))
        if reference_key in disputed_dates:
            flags.append("conflicting_reference_close")
        elif q.get("status") == "ok" and reference_key in prior_bars:
            prior_price = prior_bars[reference_key][1]
            reference_price = q.get("reference_close")
            if valid_price(reference_price) and materially_different(prior_price, reference_price):
                flags.append("reference_close_differs_from_prior_bar")
        if flags:
            q["quality_flags"] = list(dict.fromkeys([*q.get("quality_flags", []), *flags]))
            q["usable_for_return_analysis"] = False
    return data
