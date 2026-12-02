"""The showcase wave on the demo page: 400 loans with one of every planted problem, then the same wave
after the prior servicer sends a corrected file for the three blockers. The loan-level problems stay,
held for review."""

from __future__ import annotations

from .data import DEFECTS, Wave, build

SHOWCASE = {"seed": 2026, "loans": 400, "defects": [{"type": k} for k in DEFECTS]}
BLOCKER_DEFECTS = {"investor_mismatch", "rate_mismatch", "missing_loan"}


def first_pull() -> Wave:
    return build(SHOWCASE)


def after_fixes() -> Wave:
    """The same wave with the blockers corrected, loan for loan."""
    wave = build(SHOWCASE)
    clean = build({"seed": SHOWCASE["seed"], "loans": SHOWCASE["loans"]})
    clean_loans = {ln["loan_id"]: ln for ln in clean.loans}
    for t in [t for t in wave.truth if t["defect"] in BLOCKER_DEFECTS]:
        good = clean_loans[t["loan_id"]]
        if t["defect"] == "missing_loan":
            wave.loans.append(dict(good))
            wave.loans.sort(key=lambda ln: ln["loan_id"])
            wave.txns.extend(x for x in clean.txns if x["loan_id"] == t["loan_id"])
        else:
            ln = next(ln for ln in wave.loans if ln["loan_id"] == t["loan_id"])
            ln["investor"], ln["note_rate"] = good["investor"], good["note_rate"]
        wave.truth.remove(t)
    return wave
