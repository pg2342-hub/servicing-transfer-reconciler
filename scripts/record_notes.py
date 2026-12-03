"""Record Claude's exception notes for the showcase wave (first data pull) into docs/notes.json.

Runs in GitHub Actions with the ANTHROPIC_API_KEY secret (workflow "Record notes"); the demo page shows
the recorded run, with tokens, cost, latency, and whether the number guard passed each note.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import anthropic  # noqa: E402

from stx.checks import reconcile  # noqa: E402
from stx.explain import MODEL, write_note  # noqa: E402
from stx.showcase import first_pull  # noqa: E402


def main() -> int:
    wave = first_pull()
    loans = {ln["loan_id"]: ln for ln in wave.loans}
    r = reconcile(wave)
    client = anthropic.Anthropic(max_retries=8)
    notes = []
    for e in r["exceptions"]:
        if e["route"] == "auto_clear":
            continue
        res = write_note(e, loans.get(e["loan_id"]), client)
        notes.append({"code": e["code"], "loan_id": e["loan_id"], "pool_id": e["pool_id"]} | res)
        print(e["code"], e["loan_id"] or e["pool_id"], res["status"], res.get("numbers_not_in_evidence"))
    ok = [n for n in notes if n["status"] == "ok"]
    summary = {
        "model": MODEL,
        "notes": len(notes),
        "passed_guard": len(ok),
        "blocked": sum(n["status"] == "blocked" for n in notes),
        "refused": sum(n["status"] == "refused" for n in notes),
        "cost_usd": round(sum(n.get("cost_usd", 0) for n in notes), 4),
        "mean_latency_s": round(sum(n["latency_s"] for n in notes) / max(len(notes), 1), 2),
    }
    out = {"summary": summary, "notes": notes}
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "notes.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
