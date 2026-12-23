"""Offline video quotes. Round each line before adding it to the total."""
from decimal import Decimal, ROUND_HALF_UP


def amount(value):
    n = Decimal(str(value))
    if not n.is_finite() or n < 0:
        raise ValueError("Expected a finite non-negative amount")
    return n


def money(value):
    return amount(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def ledger(manifest, rate, minimum=0, reserve="0.10", receipts=None, cap=None):
    rate, minimum, reserve = map(amount, (rate, minimum, reserve))
    receipts = receipts or {}
    rows = {}
    for shot in manifest["shots"]:
        sid = shot["id"]
        if sid in rows or not amount(shot["duration"]):
            raise ValueError("Duplicate ID or zero duration")
        seconds = max(minimum, amount(shot["duration"]))
        cost = money(rate * seconds)
        held = money(cost * (1 + reserve))
        paid = money(receipts[sid]) if sid in receipts else None
        rows[sid] = dict(seconds=str(seconds), estimate=str(cost), reserved=str(held),
                         reported=str(paid) if paid is not None else None,
                         pending=paid is None)
    if receipts.keys() - rows.keys():
        raise ValueError("Receipt references unknown shot")
    totals = {k: str(money(sum(Decimal(r[k]) for r in rows.values() if r[k] is not None)))
              for k in ("estimate", "reserved", "reported")}
    totals["pending"] = sum(r["pending"] for r in rows.values())
    return dict(shots=rows, totals=totals,
                over_budget=cap is not None and Decimal(totals["reserved"]) > amount(cap))
