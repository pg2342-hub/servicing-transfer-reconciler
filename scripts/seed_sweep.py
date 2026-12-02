"""Run every eval case on seven seeds it was not written with. Fails below 100%: the checks are exact
rules, so a miss on a new seed is a bug, not noise."""

from __future__ import annotations

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "eval"))

from agent import reconciler  # noqa: E402
from checks import checks  # noqa: E402
from golive_gate.checks import FAIL  # noqa: E402


class Case:
    def __init__(self, raw: dict, seed: int):
        self.id, self.group, self.expected = raw["id"], raw["group"], raw["expected"]
        self.input = dict(raw["input"], seed=seed)


def main() -> int:
    raw = yaml.safe_load((ROOT / "eval" / "cases.yml").read_text())["cases"]
    passed = total = 0
    misses = []
    for c in raw:
        for k in range(1, 8):
            case = Case(c, c["input"]["seed"] + 1000 * k)
            out = reconciler(case.input)
            ok = True
            for chk in checks:
                v = chk.run(case, out)
                if v.result == FAIL:
                    ok = False
                    misses.append(f"{c['id']} seed {case.input['seed']}: {chk.id}")
            passed += ok
            total += 1
    print(f"seed sweep: {passed} of {total} case runs pass every check")
    for m in misses[:20]:
        print("  miss:", m)
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
