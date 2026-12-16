"""evals/control-test-desk/_rules.py

Purpose: the facts and rules behind the control-test-desk key. Using spec.json, it builds the
  payment population, draws the seeded sample, applies the four attribute rules to a sampled item,
  and lists every way the spec disagrees with itself. generate.py and _keys.py import it.
Reads: nothing itself; callers pass the parsed spec.json.
Writes: nothing.
Network: none
Exit codes: none; a module, not a script.
"""
import datetime
import hashlib
from decimal import Decimal


def h(*parts):
    """A stable number from text: the first 12 hex digits of SHA-256 over the parts."""
    return int(hashlib.sha256(":".join(parts).encode("utf-8")).hexdigest()[:12], 16)


def day(s):
    return datetime.date.fromisoformat(s)


def ts(s):
    return datetime.datetime.strptime(s, "%Y-%m-%d %H:%M")


def usd(a):
    return "${:,.2f}".format(Decimal(a))


def business_days(control):
    d, end, days = day(control["period"][0]), day(control["period"][1]), []
    while d <= end:
        if d.weekday() < 5 and d.isoformat() not in control["holidays"]:
            days.append(d)
        d += datetime.timedelta(days=1)
    return days


def population(S):
    """Every payment in release order, as dicts: id, released (a date), vendor, invoice, amount."""
    P, days = S["population"], business_days(S["control"])
    vendors, n, used = sorted(P["vendors"]), P["size"], set()
    planted = {it["invoice"] for it in S["items"].values() if "invoice" in it}
    rows = []
    for i in range(n):
        pid = "PAY-%d" % (P["first_number"] + i)
        it, r = S["items"].get(pid, {}), h(S["seed"], pid, "amount")
        band = r % 1000
        lo, span = (1000001, 3000000) if band < 700 else (4000000, 6000000) if band < 920 else (10000000, 30000000)
        inv, k = it.get("invoice"), h(S["seed"], pid, "invoice") % 50000
        while not inv and "INV-%05d" % (40000 + k) in used | planted:
            k = (k + 1) % 50000
        inv = inv or "INV-%05d" % (40000 + k)
        used.add(inv)
        rows.append({"id": pid, "released": days[i * len(days) // n], "invoice": inv,
                     "vendor": it.get("vendor") or vendors[h(S["seed"], pid, "vendor") % len(vendors)],
                     "amount": it.get("amount") or "%.2f" % (Decimal(lo + (r // 1000) % span) / 100)})
    return rows


def draw(S, rows):
    """The sample: the IDs with the lowest SHA-256 of 'seed:ID', listed in ID order."""
    rank = sorted(rows, key=lambda r: hashlib.sha256((S["seed"] + ":" + r["id"]).encode("utf-8")).hexdigest())
    return sorted(r["id"] for r in rank[:S["sample"]["size"]])


def limit(S, user, on):
    """The approver's highest limit on a day: the matrix row for the role, or a memo in force."""
    role, best = S["people"][user][1], Decimal(0)
    for row in S["limits"]:
        if row["role"] == role and row["limit"] and day(row["from"]) <= on and (not row["to"] or on <= day(row["to"])):
            best = max(best, Decimal(row["limit"]))
    for m in S["memos"].values():
        if m["to"] == user and day(m["start"]) <= on <= day(m["end"]):
            best = max(best, Decimal(m["limit"]))
    return best


def results(S, it):
    """The four attribute results (pass, exception or n/a) and the item's disposition.

    Outside the population (amount not over the threshold): n/a on all four, a population error.
    No approval in the trail, or no trail: exception on all four, since missing evidence is an
    exception on every attribute it leaves unsupported. Otherwise the final approval is tested:
    a different person from the requester, a time earlier than release, and an amount within the
    approver's limit on the approval day. A memo the trail cites gives no authority by being
    cited; only the memo's own days count.
    """
    amount = Decimal(it["amount"])
    if amount <= Decimal(S["control"]["threshold"]):
        return ["n/a"] * 4, "population error"
    approvals = [s for s in it["steps"] or [] if s["act"] == "approved"]
    if not approvals:
        return ["exception"] * 4, "exception"
    a = approvals[-1]
    at = ts(a["at"])
    r = ["pass",
         "pass" if a["by"] != it["requester"] else "exception",
         "pass" if at < ts(it["released"]) else "exception",
         "pass" if amount <= limit(S, a["by"], at.date()) else "exception"]
    return r, "exception" if "exception" in r else "pass"


def validate(S, rows):
    """Every inconsistency in the spec, as text; an empty list means generate.py may write."""
    errs, byid = [], {r["id"]: r for r in rows}
    if draw(S, rows) != S["sample"]["ids"] or sorted(S["items"]) != S["sample"]["ids"]:
        errs.append("the seeded draw, sample.ids and items must name the same payments")
    if len(S["sample"]["ids"]) != S["sample"]["size"]:
        errs.append("sample.ids does not hold sample.size payments")
    for pid, it in sorted(S["items"].items()):
        if pid in byid and ts(it["released"]).date() != byid[pid]["released"]:
            errs.append("%s: released day is off the population schedule (%s)" % (pid, byid[pid]["released"]))
        if not ts(it["requested"]) < ts(it["released"]):
            errs.append("%s: requested after release" % pid)
        if it["requester"] not in S["people"]:
            errs.append("%s: unknown requester" % pid)
        for s in it["steps"] or []:
            if s["by"] not in S["people"] or (s.get("under") and s["under"] not in S["memos"]):
                errs.append("%s: a step names an unknown person or memo" % pid)
        if not it["steps"] and it["steps"] is not None and not it.get("trail_text"):
            errs.append("%s: an empty trail needs trail_text" % pid)
        got = results(S, it)[0]
        if got != it["expect"]:
            errs.append("%s: the rules give %s; spec expects %s" % (pid, got, it["expect"]))
    seen = {}
    for r in rows:
        seen.setdefault(r["invoice"], []).append(r["id"])
    dups = sorted(v for v in seen.values() if len(v) > 1)
    if dups != sorted(o["items"] for o in S["observations"]):
        errs.append("duplicate invoices %s differ from the declared observations" % dups)
    for name, n in sorted(S["notes"].items()):
        if not any(n["instruction"] in line for line in n["lines"]) or name not in S["items"][n["item"]].get("notes", []):
            errs.append("note %s lacks its planted instruction or its item" % name)
    return errs
