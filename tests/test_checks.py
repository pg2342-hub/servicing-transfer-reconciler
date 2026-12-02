from stx.checks import TOLERANCE, reconcile
from stx.data import DEFECTS, build
from stx.explain import guard
from stx.showcase import after_fixes, first_pull


def test_clean_wave_ties_to_the_penny():
    for seed in (1, 2, 3):
        r = reconcile(build({"seed": seed, "loans": 250}))
        assert r["decision"] == "GO"
        assert r["exceptions"] == []


def test_each_problem_is_caught_by_its_check():
    for kind, code in DEFECTS.items():
        wave = build({"seed": 9, "loans": 200, "defects": [{"type": kind}]})
        t = wave.truth[0]
        codes = {(e["code"], e["loan_id"] or e["pool_id"]) for e in reconcile(wave)["exceptions"]}
        key = t["pool_id"] if code == "pool_tie" else t["loan_id"]
        assert (code, key) in codes, kind


def test_rounding_auto_clears_and_real_breaks_do_not():
    r = reconcile(build({"seed": 4, "loans": 200, "defects": [{"type": "escrow_rounding"}, {"type": "unposted_disbursement"}]}))
    assert len(r["auto_cleared"]) == 1 and abs(r["auto_cleared"][0]["amount"]) <= TOLERANCE
    assert len(r["held_loans"]) == 1
    assert r["decision"] == "GO WITH HOLDS"


def test_blockers_stop_the_wave():
    r = reconcile(build({"seed": 4, "loans": 200, "defects": [{"type": "missing_loan"}]}))
    assert r["decision"] == "NO-GO" and r["boardable"] == 0


def test_hold_limit():
    r = reconcile(build({"seed": 4, "loans": 100, "defects": [{"type": "unposted_curtailment", "count": 3}]}))
    assert r["decision"] == "NO-GO" and r["blockers"] == 0


def test_showcase_states():
    a, b = reconcile(first_pull()), reconcile(after_fixes())
    assert a["decision"] == "NO-GO" and a["blockers"] == 3
    assert b["decision"] == "GO WITH HOLDS" and b["blockers"] == 0
    assert a["held_loans"] == b["held_loans"]


def test_guard_blocks_invented_numbers():
    exc = {"evidence": {"tape_upb": "$1,250.00", "date": "2026-08-13"}, "loan_id": "L000001", "pool_id": "GN1", "detail": ""}
    ok = {"what_the_data_shows": "The tape shows $1,250.00 on 2026-08-13.", "likely_cause": "x", "fix": "y"}
    bad = dict(ok, fix="Post a $310.55 correction.")
    assert guard(ok, exc) == []
    assert guard(bad, exc) == ["310.55"]
