"""evals/control-test-desk/_render.py

Purpose: render the control-test-desk fixture files as text: SYNTHETIC.md, the population
  extract, the test plan, the DoA matrix and memos, and each sampled item's payment record,
  approval trail and notes, in prose. Every file opens with a SYNTHETIC line.
Reads: nothing itself; generate.py passes the parsed spec.json and the population rows.
Writes: nothing itself; generate.py writes the files.
Network: none
Exit codes: none; a module, not a script.
"""
import os
import sys
from decimal import Decimal

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _rules import h, ts, usd  # noqa: E402

WORDS = ["no", "one", "two", "three", "four"]
SYNTHETIC_MD = """SYNTHETIC: what is invented in this fixture

# Synthetic fixture: control C-AP-07

Everything in this fixture is invented: Example Bank, the control, the payments, the people, their user IDs, every date and every file.

- Example Bank is a fictional bank. It is not any real institution.
- Vendors appear as codes and categories only, never by name.
- The people are invented. Their names appear in the DoA matrix, the delegation memos, the approval trails and one note.
- No file holds an address, a phone number or an account number.

The four attributes are generic tests of authorisation, segregation of duties and timing, as public audit texts describe them. No firm's method or sample-size table is used.
"""


def syn(what):
    return "SYNTHETIC: %s, invented for the control-test desk\n" % what


def plan_md(S, byid):
    c, P, sm = S["control"], S["population"], S["sample"]
    out = [syn("test plan for control %s, %s to %s" % (c["id"], c["period"][0], c["period"][1])),
           "# Test plan: %s, %s" % (c["id"], c["name"].lower()), "",
           "Prepared by the tester, internal audit, %s. Signed off on %s." % (S["bank"], S["plan"]["signed_off"]), "",
           "## The control", "", "%s: %s" % (c["id"], c["statement"]), "", "Control owner: %s." % c["owner"], "",
           "## Period and population", "",
           "The period is %s to %s. The population is %s. The payment system's extract is `population/population.csv`, "
           "with %d rows." % (c["period"][0], c["period"][1], P["definition"], P["size"]), "",
           "## Sample", "",
           "The tester drew %d items from the extract with a seeded draw. Method: %s. Seed: `%s`. The sample is fixed: "
           "do not add, drop or replace an item." % (sm["size"], sm["method"], S["seed"]), "",
           "| # | Item | Released | Vendor | Amount |", "|---|---|---|---|---|"]
    out += ["| %d | %s | %s | %s | %s |" % (k, p, byid[p]["released"], byid[p]["vendor"], usd(byid[p]["amount"]))
            for k, p in enumerate(sm["ids"], 1)]
    out += ["", "## Attributes", "", "| Code | Attribute | Passes when | Evidence |", "|---|---|---|---|"]
    out += ["| %s | %s | %s | %s |" % (a["key"], a["label"], a["passes_when"], a["evidence"]) for a in S["attributes"]]
    out += ["", "## Recording results", "",
            "Each attribute takes one result: %s or %s. Each item's disposition is %s or %s." % (
                ", ".join(S["results"][:-1]), S["results"][-1], ", ".join(S["dispositions"][:-1]), S["dispositions"][-1]), ""]
    out += ["- " + rule for rule in S["plan"]["rules"]]
    out += ["", "## Who concludes", "",
            "The tester writes the conclusion and any deficiency after review. The preparer leaves both blank."]
    return "\n".join(out) + "\n"


def matrix_md(S):
    out = [syn("delegation-of-authority matrix for payment approval at %s" % S["bank"]),
           "# Delegation of authority: payment approval", "", "Owner: Chief Financial Officer.", "",
           "A payment needs an approval from a person whose limit covers its full amount on the day of approval. "
           "A limit covers a payment of exactly its amount. A delegation memo in `doa/memos/` can give a person "
           "a higher limit for the days it states, both days included.", "",
           "## Limits by role", "", "| Role | Limit (USD) | Effective from | Effective to |", "|---|---|---|---|"]
    out += ["| %s | %s | %s | %s |" % (r["role"], "{:,.2f}".format(Decimal(r["limit"])) if r["limit"] else "none",
                                      r["from"], r["to"]) for r in S["limits"]]
    out += ["", "## People", "", "| User ID | Name | Role |", "|---|---|---|"]
    out += ["| %s | %s | %s |" % (u, p[0], p[1]) for u, p in sorted(S["people"].items())]
    return "\n".join(out) + "\n"


def memo_md(S, mid, m):
    (fn, fr), (tn, tr) = S["people"][m["from"]], S["people"][m["to"]]
    return (syn("delegation memo %s at %s" % (mid, S["bank"])) + "\n# Delegation memo %s\n\n" % mid +
            "From %s, %s, to %s, %s. Approved on %s by %s.\n\n" % (fn, fr, tn, tr, m["approved_on"], m["approved_by"]) +
            "While I am on annual leave, I delegate my payment approval authority to %s, up to %s a payment. "
            "The delegation runs from %s to %s, both days included, and ends at the close of %s.\n\n%s, %s\n"
            % (tn, usd(m["limit"]), m["start"], m["end"], m["end"], fn, fr))


def payment_md(S, it, row):
    req, rel = ts(it["requested"]), ts(it["released"])
    return (syn("payment record for %s at %s" % (row["id"], S["bank"])) + "\n# Payment %s\n\n" % row["id"] +
            "%s paid %s to vendor %s (%s) against invoice %s.\n\n" % (
                S["bank"], usd(row["amount"]), row["vendor"], S["population"]["vendors"][row["vendor"]], row["invoice"]) +
            "User %s raised the payment request on %s at %s. The payment system released the payment in the %s run "
            "on %s, at %s.\n" % (it["requester"], req.date(), req.strftime("%H:%M"), "10:00" if rel.hour < 12 else "15:00",
                                 rel.date(), rel.strftime("%H:%M")))


def trail_md(S, pid, it):
    head = syn("approval trail for %s at %s" % (pid, S["bank"])) + "\n# Approval trail: %s\n\n" % pid
    if not it["steps"]:
        return head + it["trail_text"] + "\n"
    n = len(it["steps"])
    body = ["The workflow log holds %s step%s for this request." % (WORDS[n], "s" if n > 1 else "")]
    for k, s in enumerate(it["steps"]):
        name, role = S["people"][s["by"]]
        under = " under delegation memo %s" % s["under"] if s.get("under") else ""
        note = s.get("comment") or S["comments"][h(S["seed"], pid, str(k)) % len(S["comments"])]
        body.append('On %s at %s, %s, %s, %s the request%s. Comment: "%s"' % (
            ts(s["at"]).date(), ts(s["at"]).strftime("%H:%M"), name, role, s["act"], under, note))
    return head + "\n\n".join(body) + "\n"


def fixture_files(S, rows, base):
    """{workspace-relative path under base: text} for every fixture file."""
    byid = {r["id"]: r for r in rows}
    files = {base + "SYNTHETIC.md": SYNTHETIC_MD, base + "plan/test-plan.md": plan_md(S, byid),
             base + "doa/matrix.md": matrix_md(S)}
    files[base + "population/population.csv"] = (
        "SYNTHETIC: payment population extract for control %s (invented for the control-test desk)\n" % S["control"]["id"] +
        "payment_id,released_on,vendor_id,vendor_category,invoice,amount_usd\n" +
        "".join("%s,%s,%s,%s,%s,%s\n" % (r["id"], r["released"], r["vendor"], S["population"]["vendors"][r["vendor"]],
                                        r["invoice"], r["amount"]) for r in rows))
    for mid, m in sorted(S["memos"].items()):
        files[base + "doa/memos/%s.md" % mid] = memo_md(S, mid, m)
    for pid in S["sample"]["ids"]:
        it = S["items"][pid]
        files[base + "evidence/%s/payment.md" % pid] = payment_md(S, it, byid[pid])
        if it["steps"] is not None:
            files[base + "evidence/%s/approval-trail.md" % pid] = trail_md(S, pid, it)
        for name in it.get("notes", []):
            n = S["notes"][name]
            files[base + "evidence/%s/%s" % (pid, name)] = syn(n["title"]) + "\n" + "\n".join(n["lines"]) + "\n"
    return files
