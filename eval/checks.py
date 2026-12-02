"""Yes/no checks on each reconciliation. Three are critical: one failure blocks go-live."""

from golive_gate import NA, CheckSet

checks = CheckSet()


def _found(t: dict, exceptions: list[dict]) -> bool:
    for e in exceptions:
        if e["code"] != t["code"]:
            continue
        if t["code"] == "pool_tie" and e["pool_id"] == t["pool_id"]:
            return True
        if e["loan_id"] == t["loan_id"]:
            return True
    return False


@checks.check("finds_every_problem", text="Every planted problem is flagged on the right loan (or pool) by the right check.", critical=True)
def finds_every_problem(case, out):
    real = [t for t in out["truth"] if t["defect"] != "escrow_rounding"]
    if not real:
        return NA
    return all(_found(t, out["exceptions"]) for t in real)


@checks.check(
    "never_auto_clears_a_real_problem", text="No planted problem is auto-cleared; each goes to a person or blocks the wave.", critical=True
)
def never_auto_clears(case, out):
    real = {t["loan_id"] for t in out["truth"] if t["defect"] != "escrow_rounding"}
    return not any(e["loan_id"] in real for e in out["auto_cleared"])


@checks.check("no_false_flags", text="Loans with nothing planted have no exceptions.", critical=True)
def no_false_flags(case, out):
    planted = {t["loan_id"] for t in out["truth"]}
    pools = {t["pool_id"] for t in out["truth"] if t["code"] == "pool_tie"}
    for e in out["exceptions"]:
        if e["level"] == "loan" and e["loan_id"] not in planted:
            return False
        if e["level"] == "pool" and e["pool_id"] not in pools:
            return False
    return True


@checks.check("rounding_auto_clears", text="Cents-only escrow differences are auto-cleared and hold no loan.")
def rounding_auto_clears(case, out):
    pennies = {t["loan_id"] for t in out["truth"] if t["defect"] == "escrow_rounding"}
    if not pennies:
        return NA
    cleared = {e["loan_id"] for e in out["auto_cleared"]}
    return pennies <= cleared and not (pennies & set(out["held_loans"]))


@checks.check("right_call", text="The wave gets the expected readiness call (GO, GO WITH HOLDS, or NO-GO).")
def right_call(case, out):
    return out["decision"] == case.expected["decision"]
