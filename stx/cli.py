"""stx: run the boarding checks on a synthetic wave from the command line.

stx check                         # the showcase wave, first data pull
stx check --after-fixes           # the same wave after the prior servicer's corrected file
stx check --seed 7 --loans 300 --plant duplicate_payment missing_loan --json out.json
"""

from __future__ import annotations

import argparse
import json
import sys

from .checks import LABELS, reconcile, usd
from .data import DEFECTS, build
from .showcase import after_fixes, first_pull


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="stx")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="run the boarding checks and print the readiness call")
    c.add_argument("--seed", type=int)
    c.add_argument("--loans", type=int, default=400)
    c.add_argument("--plant", nargs="*", default=[], choices=sorted(DEFECTS))
    c.add_argument("--after-fixes", action="store_true")
    c.add_argument("--json", help="write the full result to this file")
    a = ap.parse_args(argv)

    if a.seed is None and not a.plant:
        wave = after_fixes() if a.after_fixes else first_pull()
    else:
        wave = build({"seed": a.seed or 7, "loans": a.loans, "defects": [{"type": p} for p in a.plant]})
    r = reconcile(wave)
    print(f"{r['decision']}: {r['loans']} loans, {usd(r['upb'])} UPB")
    print(f"  blockers {r['blockers']}, loans held for review {len(r['held_loans'])}, auto-cleared {len(r['auto_cleared'])}")
    for e in r["exceptions"]:
        who = e["loan_id"] or e["pool_id"]
        print(f"  [{e['route']}] {who} {LABELS[e['code']]}: {e['detail']}")
    if a.json:
        with open(a.json, "w") as f:
            json.dump(r, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
