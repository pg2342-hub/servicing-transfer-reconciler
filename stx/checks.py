"""Boarding checks on a transfer wave, and the routing rule for each exception.

Every check is deterministic and states its evidence as numbers from the file, so a person (or a model
writing the note) can trace each exception back to the rows that caused it.

Routing (the pilot's autonomy rule):
- auto_clear: a balance or escrow difference of $1.00 or less. Cleared without a person, listed for the
  weekly sample audit.
- review: a loan-level problem. The loan is held out of the wave until a person clears it.
- blocker: a problem that breaks investor reporting (pool totals, investor code, the P&I being collected).
  The wave does not board until it is fixed.
"""

from __future__ import annotations

from collections import Counter, defaultdict

from .data import Wave, month_add, pi_cents

TOLERANCE = 100  # cents: differences at or under $1.00 are rounding
HOLD_LIMIT = 0.02  # a wave can board with up to 2% of its loans held

BLOCKERS = {"pool_tie", "investor_pool", "pi_amount"}
LABELS = {
    "balance_rollforward": "Balance does not roll forward",
    "escrow_tie": "Escrow does not tie",
    "due_date": "Next due date does not match payments",
    "investor_pool": "Investor code disagrees with pool",
    "orphan_reversal": "Reversal of a payment that never posted",
    "duplicate_txn": "Same payment exported twice",
    "program_mip": "FHA loan with no monthly MIP",
    "pi_amount": "Note rate does not produce the P&I",
    "pool_tie": "Pool does not tie to the investor report",
}


def usd(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    return f"{sign}${abs(cents) / 100:,.2f}"


def _route(code: str, amount: int | None) -> str:
    if code in BLOCKERS:
        return "blocker"
    if code in ("balance_rollforward", "escrow_tie") and amount is not None and abs(amount) <= TOLERANCE:
        return "auto_clear"
    return "review"


def _exc(code: str, loan: dict | None, detail: str, evidence: dict, amount: int | None = None, pool_id: str | None = None) -> dict:
    return {
        "code": code,
        "label": LABELS[code],
        "level": "loan" if loan else "pool",
        "loan_id": loan["loan_id"] if loan else None,
        "pool_id": loan["pool_id"] if loan else pool_id,
        "detail": detail,
        "evidence": evidence,
        "amount": amount,
        "route": _route(code, amount),
    }


def _ym(s: str) -> tuple[int, int]:
    return int(s[:4]), int(s[5:7])


def check_loan(ln: dict, txns: list[dict], pools: dict[str, str]) -> list[dict]:
    out = []
    ids = {t["txn_id"] for t in txns}

    # Every event in the history has to have happened: reversals must point at a payment in the file,
    # and no payment may appear twice.
    for t in txns:
        if t["type"] == "NSF_REVERSAL" and t.get("reverses") not in ids:
            out.append(
                _exc(
                    "orphan_reversal",
                    ln,
                    f"Reversal {t['txn_id']} on {t['date']} returns payment {t['reverses']}, which is not in the history.",
                    {
                        "reversal": t["txn_id"],
                        "reverses": t["reverses"],
                        "date": t["date"],
                        "principal": usd(t["principal"]),
                        "escrow": usd(t["escrow"]),
                    },
                )
            )
    seen = Counter((t["date"], t["ref"], t["principal"], t["interest"], t["escrow"]) for t in txns if t["type"] == "PAYMENT")
    for key, c in seen.items():
        if c > 1:
            out.append(
                _exc(
                    "duplicate_txn",
                    ln,
                    f"Payment {key[1]} on {key[0]} appears {c} times.",
                    {"date": key[0], "ref": key[1], "times": c, "principal": usd(key[2]), "escrow": usd(key[4])},
                )
            )

    principal = sum(t["principal"] for t in txns)
    escrow = sum(t["escrow"] for t in txns)
    want_upb = ln["open_upb"] - principal
    if want_upb != ln["upb"]:
        diff = ln["upb"] - want_upb
        out.append(
            _exc(
                "balance_rollforward",
                ln,
                f"Opening balance {usd(ln['open_upb'])} less {usd(principal)} principal applied is {usd(want_upb)}; the tape says {usd(ln['upb'])}.",
                {
                    "open_upb": usd(ln["open_upb"]),
                    "principal_applied": usd(principal),
                    "expected_upb": usd(want_upb),
                    "tape_upb": usd(ln["upb"]),
                    "difference": usd(diff),
                },
                amount=diff,
            )
        )
    want_esc = ln["open_escrow"] + escrow
    if want_esc != ln["escrow_balance"]:
        diff = ln["escrow_balance"] - want_esc
        out.append(
            _exc(
                "escrow_tie",
                ln,
                f"Opening escrow {usd(ln['open_escrow'])} plus {usd(escrow)} net activity is {usd(want_esc)}; the tape says {usd(ln['escrow_balance'])}.",
                {
                    "open_escrow": usd(ln["open_escrow"]),
                    "net_activity": usd(escrow),
                    "expected_escrow": usd(want_esc),
                    "tape_escrow": usd(ln["escrow_balance"]),
                    "difference": usd(diff),
                },
                amount=diff,
            )
        )

    paid = sum(1 for t in txns if t["type"] == "PAYMENT") - sum(1 for t in txns if t["type"] == "NSF_REVERSAL")
    want_due = month_add(_ym(ln["open_next_due"]), paid)
    if want_due != _ym(ln["next_due"]):
        nd = f"{want_due[0]:04d}-{want_due[1]:02d}-01"
        out.append(
            _exc(
                "due_date",
                ln,
                f"Next due {ln['open_next_due']} plus {paid} installments paid is {nd}; the tape says {ln['next_due']}.",
                {"open_next_due": ln["open_next_due"], "installments_paid": paid, "expected_next_due": nd, "tape_next_due": ln["next_due"]},
            )
        )

    pool_inv = pools.get(ln["pool_id"])
    if pool_inv != ln["investor"]:
        out.append(
            _exc(
                "investor_pool",
                ln,
                f"Investor code {ln['investor']} but pool {ln['pool_id']} is a {pool_inv} pool.",
                {"investor": ln["investor"], "pool_id": ln["pool_id"], "pool_investor": pool_inv},
            )
        )

    if ln["program"] == "FHA" and ln["mip_monthly"] <= 0:
        out.append(
            _exc(
                "program_mip",
                ln,
                "FHA loan boarded with a monthly MIP of $0.00.",
                {"program": "FHA", "mip_monthly": usd(ln["mip_monthly"]), "escrow_payment": usd(ln["escrow_payment"])},
            )
        )

    want_pi = pi_cents(ln["orig_balance"], ln["note_rate"], ln["orig_term"])
    if abs(want_pi - ln["pi_amount"]) > 1:
        out.append(
            _exc(
                "pi_amount",
                ln,
                f"{ln['note_rate']:.3f}% on {usd(ln['orig_balance'])} over {ln['orig_term']} months is {usd(want_pi)} a month; the tape collects {usd(ln['pi_amount'])}.",
                {
                    "note_rate": f"{ln['note_rate']:.3f}%",
                    "orig_balance": usd(ln["orig_balance"]),
                    "orig_term": ln["orig_term"],
                    "expected_pi": usd(want_pi),
                    "tape_pi": usd(ln["pi_amount"]),
                },
                amount=ln["pi_amount"] - want_pi,
            )
        )
    return out


def check_pools(wave: Wave) -> list[dict]:
    out = []
    tape: dict[str, dict] = defaultdict(lambda: {"loans": 0, "upb": 0})
    for ln in wave.loans:
        tape[ln["pool_id"]]["loans"] += 1
        tape[ln["pool_id"]]["upb"] += ln["upb"]
    for pool, rep in sorted(wave.investor_report.items()):
        t = tape[pool]
        if t["loans"] != rep["loans"] or t["upb"] != rep["upb"]:
            out.append(
                _exc(
                    "pool_tie",
                    None,
                    f"Pool {pool}: the tape has {t['loans']} loans and {usd(t['upb'])}; the investor report has {rep['loans']} loans and {usd(rep['upb'])}.",
                    {
                        "pool_id": pool,
                        "tape_loans": t["loans"],
                        "tape_upb": usd(t["upb"]),
                        "report_loans": rep["loans"],
                        "report_upb": usd(rep["upb"]),
                        "difference": usd(t["upb"] - rep["upb"]),
                    },
                    amount=t["upb"] - rep["upb"],
                    pool_id=pool,
                )
            )
    return out


def reconcile(wave: Wave, pool_checks_only: bool = False) -> dict:
    by_loan: dict[str, list[dict]] = defaultdict(list)
    for t in wave.txns:
        by_loan[t["loan_id"]].append(t)
    exceptions = check_pools(wave)
    if not pool_checks_only:
        for ln in wave.loans:
            exceptions.extend(check_loan(ln, by_loan[ln["loan_id"]], wave.pools))
    return decide(wave, exceptions)


def decide(wave: Wave, exceptions: list[dict]) -> dict:
    blockers = [e for e in exceptions if e["route"] == "blocker"]
    held = sorted({e["loan_id"] for e in exceptions if e["route"] == "review" and e["loan_id"]})
    n = len(wave.loans)
    if blockers:
        decision = "NO-GO"
    elif len(held) > HOLD_LIMIT * n:
        decision = "NO-GO"
    elif held:
        decision = "GO WITH HOLDS"
    else:
        decision = "GO"
    return {
        "decision": decision,
        "loans": n,
        "upb": sum(ln["upb"] for ln in wave.loans),
        "exceptions": exceptions,
        "blockers": len(blockers),
        "held_loans": held,
        "auto_cleared": [e for e in exceptions if e["route"] == "auto_clear"],
        "boardable": n - len(held) if not blockers else 0,
    }
