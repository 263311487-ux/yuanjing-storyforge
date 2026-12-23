"""Reconcile a retakes export with manually supplied attempts, entirely offline."""
import argparse
from collections import defaultdict
from decimal import Decimal, MAX_PREC, localcontext
import json
from pathlib import Path
import re


def _text(row, key, where):
    value = row.get(key) if isinstance(row, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where} needs a nonempty {key}")
    return value


def _key(row, where):
    return _text(row, "episode", where), _text(row, "id", where)


def _valid_price(price):
    if not isinstance(price, dict):
        return False
    estimate, reserved = price.get("estimate"), price.get("reserved")
    return type(estimate) is int and type(reserved) is int and 0 <= estimate <= reserved < 2**53


def _plan(plan):
    currency = _text(plan, "currency", "Plan")
    if plan.get("format") != "storyforge-revision-1" or plan.get("unit") != "minor (1/100)":
        raise ValueError("Expected a retakes.json export with prices in hundredths")
    if "pricing" not in plan or not isinstance(plan["pricing"], (dict, type(None))):
        raise ValueError("Expected a pricing object or null")
    if not isinstance(plan.get("shots"), list) or not plan["shots"]:
        raise ValueError("Expected a nonempty shots list")

    priced = plan["pricing"] is not None
    selected, all_keys = {}, set()
    totals = dict(selected=0, estimate=0, reserved=0, full=0)
    for index, shot in enumerate(plan["shots"], 1):
        key = _key(shot, f"Shot {index}")
        if key in all_keys or not isinstance(shot.get("selected"), bool):
            raise ValueError(f"Shot {index} is duplicated or missing a boolean selected flag")
        all_keys.add(key)
        price = shot.get("price")
        if priced:
            if not _valid_price(price):
                raise ValueError(f"Shot {index} needs valid integer prices in hundredths")
            totals["full"] += price["estimate"]
        elif price is not None:
            raise ValueError("Unexpected shot price without plan pricing")
        if shot["selected"]:
            selected[key] = price
            totals["selected"] += 1
            if priced:
                totals["estimate"] += price["estimate"]
                totals["reserved"] += price["reserved"]
    if not priced:
        totals.update(estimate=None, reserved=None, full=None)
    summary = plan.get("summary")
    if not isinstance(summary, dict) or any(
            k not in summary or type(summary[k]) is not type(v) or summary[k] != v
            for k, v in totals.items()):
        raise ValueError("The retakes summary does not match the shot list")
    return currency, selected, all_keys, totals


def _decimal(value, where):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value):
        raise ValueError(f"{where} must be non-negative decimal text")
    return Decimal(value)


def _format(value, places):
    whole, _, fraction = format(value, "f").partition(".")
    fraction = fraction.rstrip("0").ljust(places, "0")
    return whole + "." + fraction if fraction else whole


def _attempts(receipts, currency):
    if not isinstance(receipts, list):
        raise ValueError("Expected a JSON array with one receipt per attempt")
    allowed = {"episode", "id", "attempt_id", "currency", "pending", "paid", "charged_seconds"}
    grouped, seen = defaultdict(list), {}
    for index, row in enumerate(receipts, 1):
        where = f"Receipt {index}"
        key = _key(row, where)
        name = _text(row, "attempt_id", where)
        if name != name.strip():
            raise ValueError(f"{where} attempt_id has leading or trailing whitespace")
        if row.keys() - allowed:
            raise ValueError(f"{where} contains unexpected fields")
        if row.get("currency") != currency:
            raise ValueError(f"{where} currency must match the plan")
        pending, paid = row.get("pending", False), row.get("paid")
        if not isinstance(pending, bool) or (pending and paid is not None):
            raise ValueError(f"{where} needs a boolean pending flag and no paid amount while pending")
        if not pending:
            paid = _decimal(paid, f"{where} paid")
        seconds = row.get("charged_seconds")
        if seconds is not None:
            seconds = _decimal(str(seconds), f"{where} charged_seconds")
        attempt = dict(attempt_id=name, pending=pending, paid=paid, charged_seconds=seconds)
        if name in seen:
            if seen[name] != (key, attempt):
                raise ValueError(f"{where} conflicts with an earlier attempt_id")
            continue
        seen[name] = key, attempt
        grouped[key].append(attempt)
    return grouped, len(receipts) - len(seen)


def _amounts(attempts):
    seconds = [a["charged_seconds"] for a in attempts]
    duration = sum(seconds) if seconds and None not in seconds else None
    return dict(known_paid=_sum(attempts, "paid"), charged_seconds=duration,
                pending_attempts=sum(a["pending"] for a in attempts))


def _quote(price):
    return {field: Decimal(price[field]).scaleb(-2) if price and price[field] is not None
            else None for field in ("estimate", "reserved")}


def _difference(paid, quote):
    return {"paid_minus_" + field: paid - amount
            if paid is not None and amount is not None else None for field, amount in quote.items()}


def _sum(rows, field):
    values = [r[field] for r in rows if r[field] is not None]
    return sum(values) if values else None


def _format_row(row):
    for key, value in row.items():
        if isinstance(value, Decimal):
            row[key] = _format(value, 0 if key == "charged_seconds" else 2)


def reconcile(plan, receipts):
    """Use the exported per-shot quote once, even when several retries were charged."""
    currency, selected, all_keys, budget = _plan(plan)
    grouped, duplicates = _attempts(receipts, currency)
    # Preserve sub-cent precision across all additions and differences.
    with localcontext(prec=MAX_PREC):
        shots, comparable = [], []
        for key in dict.fromkeys([*selected, *grouped]):
            attempts = grouped.get(key, [])
            scope = "selected" if key in selected else "unplanned" if key in all_keys else "unmatched"
            amounts = _amounts(attempts)
            if not attempts:
                status = "missing"
            elif amounts["pending_attempts"]:
                status = "pending" if amounts["known_paid"] is None else "partial"
            else:
                status = "finalized"
            quote = _quote(selected.get(key))
            paid = amounts["known_paid"] if status == "finalized" else None
            shot = dict(episode=key[0], id=key[1], scope=scope, status=status, attempts=attempts,
                        **amounts, **quote, **_difference(paid, quote))
            shots.append(shot)
            if paid is not None and quote["estimate"] is not None:
                comparable.append(shot)

        quote = {field: _sum(comparable, field) for field in ("estimate", "reserved")}
        paid = _sum(comparable, "known_paid")
        comparison = dict(shots=len(comparable), paid=paid, **quote, **_difference(paid, quote))
        attempts = [a for group in grouped.values() for a in group]
        totals = dict(attempts=len(attempts),
                      retries=len(attempts) - len(grouped), duplicates_ignored=duplicates,
                      missing_shots=sum(s["status"] == "missing" for s in shots),
                      **_quote(budget), **_amounts(attempts))
        for scope in ("selected", "unplanned", "unmatched"):
            subset = [s for s in shots if s["scope"] == scope]
            totals[scope + "_shots"] = len(subset)
            totals[scope + "_paid"] = _sum(subset, "known_paid")
    for row in (totals, comparison, *shots, *attempts):
        _format_row(row)
    source = plan.get("source")
    if not isinstance(source, str) or not re.fullmatch(r"[0-9a-f]{64}", source):
        source = None
    return dict(format="storyforge-receipts-1", source=source, currency=currency, totals=totals,
                comparison=comparison, shots=shots)


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"Duplicate JSON field: {key}")
        obj[key] = value
    return obj


def _read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique,
                          parse_float=Decimal)
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from exc


def main(args):
    p = argparse.ArgumentParser(prog="storyforge receipts", description=__doc__,
                                epilog="Example: storyforge receipts retakes.json receipts.json")
    p.add_argument("plan", type=Path, help="JSON exported by the retakes page")
    p.add_argument("receipts", type=Path, help="JSON array of per-attempt receipts")
    p.add_argument("--out", type=Path, help="Write a new JSON file instead of printing the report")
    a = p.parse_args(args)
    try:
        report = reconcile(_read(a.plan), _read(a.receipts))
        result = json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2)
        if a.out:
            a.out.parent.mkdir(parents=True, exist_ok=True)
            with a.out.open("x", encoding="utf-8") as out:
                out.write(result + "\n")
            print(a.out.resolve())
        else:
            print(result)
    except (ValueError, OSError, ArithmeticError) as exc:
        p.error(str(exc))
    return 0
