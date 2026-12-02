"""A synthetic servicing-transfer wave: the prior servicer's loan tape, transaction history, pool master
and investor report, with planted problems.

Everything here is made up. The shape follows a typical transfer file: one row per loan with balances at
cutoff and at the start of a 12-month history window, plus every transaction in that window. Money is in
cents (integers) so a clean wave ties to the penny.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

MONTHS = 12  # history window
CUTOFF = (2026, 11)  # the last installment month inside the window is November 2026
STATES = ["CA", "TX", "FL", "AZ", "GA", "NC", "OH", "PA", "NY", "IL", "VA", "WA", "CO", "TN", "NV"]

# Every planted problem, the check that should catch it, and what it looks like in the file.
DEFECTS = {
    "unposted_curtailment": "balance_rollforward",  # tape balance reflects a principal payment the history never shows
    "unposted_disbursement": "escrow_tie",  # escrow balance reflects a tax or insurance payment the history never shows
    "due_date_ahead": "due_date",  # next due date one month later than the payments support
    "investor_mismatch": "investor_pool",  # investor code disagrees with the pool the loan sits in
    "orphan_reversal": "orphan_reversal",  # a returned-payment reversal for a payment that never posted
    "duplicate_payment": "duplicate_txn",  # one payment exported twice
    "fha_missing_mip": "program_mip",  # FHA loan boarded with no monthly mortgage insurance premium
    "rate_mismatch": "pi_amount",  # note rate on the tape does not produce the P&I being collected
    "missing_loan": "pool_tie",  # a loan the investor report counts is missing from the tape
    "escrow_rounding": "escrow_tie",  # escrow off by cents: a rounding difference, safe to auto-clear
}


@dataclass
class Wave:
    loans: list[dict]
    txns: list[dict]
    pools: dict[str, str]  # pool_id -> investor
    investor_report: dict[str, dict]  # pool_id -> {"loans": n, "upb": cents}
    truth: list[dict] = field(default_factory=list)  # [{"defect", "loan_id", "pool_id", "code"}]


def month_add(ym: tuple[int, int], n: int) -> tuple[int, int]:
    y, m = ym
    k = y * 12 + (m - 1) + n
    return k // 12, k % 12 + 1


def ymd(ym: tuple[int, int], day: int = 1) -> str:
    return f"{ym[0]:04d}-{ym[1]:02d}-{day:02d}"


def pi_cents(orig_cents: int, rate: float, term: int = 360) -> int:
    r = rate / 100 / 12
    return round(orig_cents * r / (1 - (1 + r) ** -term))


def interest_cents(upb: int, rate: float) -> int:
    return round(upb * rate / 100 / 12)


def _loan(rng: random.Random, n: int, pools: dict[str, list[str]]) -> tuple[dict, list[dict]]:
    program = rng.choices(["FHA", "VA", "CONV"], weights=[45, 20, 35])[0]
    investor = "GNMA" if program in ("FHA", "VA") else rng.choice(["FNMA", "FHLMC"])
    pool_id = rng.choice(pools[investor])
    rate = rng.choice([5.25 + 0.125 * k for k in range(21)])
    orig = rng.randrange(150, 551) * 1000 * 100
    pi = pi_cents(orig, rate)
    age = rng.randrange(1, 49)  # installments paid before the window opens
    upb = orig
    for _ in range(age):
        upb -= pi - interest_cents(upb, rate)

    tax = rng.randrange(1800, 9000) * 100
    ins = rng.randrange(900, 3200) * 100
    mip = round(orig * 0.0055 / 12) if program == "FHA" else 0
    esc_pay = round((tax + ins) / 12) + mip
    open_escrow = rng.randrange(2, 5) * esc_pay + rng.randrange(0, 50_000)

    loan_id = f"L{n:06d}"
    window_start = month_add(CUTOFF, -(MONTHS - 1))
    first_due = month_add(window_start, -age)
    open_next_due = window_start
    # A few loans are behind: they miss the last one or two installments of the window.
    missed = rng.choices([0, 1, 2], weights=[94, 4, 2])[0]
    curtail_month = rng.randrange(MONTHS) if rng.random() < 0.06 else None

    txns, esc = [], open_escrow
    k = 0

    def tid() -> str:
        nonlocal k
        k += 1
        return f"{loan_id}-T{k:03d}"

    for i in range(MONTHS):
        due = month_add(window_start, i)
        if i < MONTHS - missed:
            intr = interest_cents(upb, rate)
            prin = pi - intr
            upb -= prin
            esc += esc_pay
            txns.append(
                {
                    "txn_id": tid(),
                    "loan_id": loan_id,
                    "date": ymd(due, rng.randrange(1, 15)),
                    "type": "PAYMENT",
                    "installment": ymd(due),
                    "principal": prin,
                    "interest": intr,
                    "escrow": esc_pay,
                    "ref": f"P{rng.randrange(10**7, 10**8)}",
                }
            )
        if mip and i < MONTHS - missed:
            esc -= mip
            txns.append(
                {
                    "txn_id": tid(),
                    "loan_id": loan_id,
                    "date": ymd(due, 20),
                    "type": "ESCROW_DISB",
                    "payee": "FHA MIP",
                    "principal": 0,
                    "interest": 0,
                    "escrow": -mip,
                }
            )
        if due[1] in (4, 10):  # property tax, twice a year
            esc -= tax // 2
            txns.append(
                {
                    "txn_id": tid(),
                    "loan_id": loan_id,
                    "date": ymd(due, 25),
                    "type": "ESCROW_DISB",
                    "payee": "County tax",
                    "principal": 0,
                    "interest": 0,
                    "escrow": -(tax // 2),
                }
            )
        if due[1] == 7:  # hazard insurance renewal
            esc -= ins
            txns.append(
                {
                    "txn_id": tid(),
                    "loan_id": loan_id,
                    "date": ymd(due, 25),
                    "type": "ESCROW_DISB",
                    "payee": "Hazard insurance",
                    "principal": 0,
                    "interest": 0,
                    "escrow": -ins,
                }
            )
        if curtail_month == i and i < MONTHS - missed:
            amt = rng.randrange(5, 60) * 10_000
            upb -= amt
            txns.append(
                {
                    "txn_id": tid(),
                    "loan_id": loan_id,
                    "date": ymd(due, 16),
                    "type": "CURTAILMENT",
                    "principal": amt,
                    "interest": 0,
                    "escrow": 0,
                    "ref": f"C{rng.randrange(10**7, 10**8)}",
                }
            )

    open_upb = orig
    for _ in range(age):
        open_upb -= pi - interest_cents(open_upb, rate)
    loan = {
        "loan_id": loan_id,
        "investor": investor,
        "pool_id": pool_id,
        "program": program,
        "state": rng.choice(STATES),
        "note_rate": rate,
        "orig_balance": orig,
        "orig_term": 360,
        "first_due": ymd(first_due),
        "pi_amount": pi,
        "escrow_payment": esc_pay,
        "mip_monthly": mip,
        "open_upb": open_upb,
        "open_escrow": open_escrow,
        "open_next_due": ymd(open_next_due),
        "upb": upb,
        "escrow_balance": esc,
        "next_due": ymd(month_add(window_start, MONTHS - missed)),
    }
    return loan, txns


def build(scenario: dict) -> Wave:
    """scenario: {"seed": int, "loans": int, "defects": [{"type": ..., "count": n}]}"""
    seed = scenario.get("seed", 7)
    n = scenario.get("loans", 400)
    rng = random.Random(seed)
    pools = {
        "GNMA": [f"GN{rng.randrange(100000, 999999)}" for _ in range(5)],
        "FNMA": [f"FN{rng.randrange(100000, 999999)}" for _ in range(3)],
        "FHLMC": [f"FR{rng.randrange(100000, 999999)}" for _ in range(2)],
    }
    loans, txns = [], []
    for i in range(n):
        loan, t = _loan(random.Random(seed * 100_003 + i), i + 1, pools)
        loans.append(loan)
        txns.extend(t)
    pool_of = {p: inv for inv, ps in pools.items() for p in ps}
    report: dict[str, dict] = {p: {"loans": 0, "upb": 0} for p in pool_of}
    for ln in loans:
        report[ln["pool_id"]]["loans"] += 1
        report[ln["pool_id"]]["upb"] += ln["upb"]
    wave = Wave(loans=loans, txns=txns, pools=pool_of, investor_report=report)
    plant(wave, scenario.get("defects", []), random.Random(seed + 991))
    return wave


def _txns_of(wave: Wave, loan_id: str) -> list[dict]:
    return [t for t in wave.txns if t["loan_id"] == loan_id]


def plant(wave: Wave, defects: list[dict], rng: random.Random) -> None:
    used: set[str] = set()

    def pick(cond=lambda ln: True) -> dict:
        pool = [ln for ln in wave.loans if ln["loan_id"] not in used and cond(ln)]
        ln = rng.choice(pool)
        used.add(ln["loan_id"])
        return ln

    current = lambda ln: ln["next_due"] == ymd(month_add(CUTOFF, 1))  # noqa: E731

    for d in defects:
        for _ in range(d.get("count", 1)):
            kind = d["type"]
            if kind == "unposted_curtailment":
                ln = pick()
                amt = rng.randrange(10, 80) * 10_000
                ln["upb"] -= amt
                wave.investor_report[ln["pool_id"]]["upb"] -= amt  # the prior servicer reported the balance it carried
            elif kind == "unposted_disbursement":
                ln = pick()
                ln["escrow_balance"] -= rng.randrange(400, 3000) * 100
            elif kind == "due_date_ahead":
                ln = pick()
                y, m = int(ln["next_due"][:4]), int(ln["next_due"][5:7])
                ln["next_due"] = ymd(month_add((y, m), 1))
            elif kind == "investor_mismatch":
                ln = pick(lambda x: x["investor"] == "GNMA")
                ln["investor"] = "FNMA"
            elif kind == "orphan_reversal":
                ln = pick(current)
                pays = [t for t in _txns_of(wave, ln["loan_id"]) if t["type"] == "PAYMENT"]
                last = pays[-1]
                # The reversal points at a payment id that is not in the file, and the tape balances
                # were rolled back as if a real payment had been returned.
                fake = last["txn_id"].rsplit("-T", 1)[0] + "-T999"
                wave.txns.append(
                    {
                        "txn_id": fake.replace("T999", "T998"),
                        "loan_id": ln["loan_id"],
                        "date": last["date"][:8] + "28",
                        "type": "NSF_REVERSAL",
                        "reverses": fake,
                        "principal": -last["principal"],
                        "interest": -last["interest"],
                        "escrow": -last["escrow"],
                    }
                )
                ln["upb"] += last["principal"]
                wave.investor_report[ln["pool_id"]]["upb"] += last["principal"]
                ln["escrow_balance"] -= last["escrow"]
                y, m = int(ln["next_due"][:4]), int(ln["next_due"][5:7])
                ln["next_due"] = ymd(month_add((y, m), -1))
            elif kind == "duplicate_payment":
                ln = pick(current)
                pays = [t for t in _txns_of(wave, ln["loan_id"]) if t["type"] == "PAYMENT"]
                dup = dict(pays[rng.randrange(len(pays))])
                dup["txn_id"] = dup["txn_id"].rsplit("-T", 1)[0] + "-T990"
                wave.txns.append(dup)
            elif kind == "fha_missing_mip":
                ln = pick(lambda x: x["program"] == "FHA")
                ln["escrow_payment"] -= ln["mip_monthly"]
                ln["mip_monthly"] = 0
            elif kind == "rate_mismatch":
                ln = pick()
                ln["note_rate"] = round(ln["note_rate"] + 0.25, 3)
            elif kind == "missing_loan":
                ln = pick()
                wave.loans.remove(ln)
                wave.txns = [t for t in wave.txns if t["loan_id"] != ln["loan_id"]]
            elif kind == "escrow_rounding":
                ln = pick()
                ln["escrow_balance"] += rng.choice([-1, 1]) * rng.randrange(1, 99)
            else:
                raise ValueError(f"unknown defect {kind}")
            wave.truth.append({"defect": kind, "loan_id": ln["loan_id"], "pool_id": ln["pool_id"], "code": DEFECTS[kind]})
