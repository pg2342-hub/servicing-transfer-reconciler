"""Build the GitHub Pages demo in docs/: the showcase wave in both states, every exception (with Claude's
recorded note when docs/notes.json exists), the pool tie-out, both gate reports, and the Gestalt provider.

Run after any change to the checks: python scripts/build_demo.py, then scripts/demo_chrome.py.
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from golive_gate.cli import main as golive  # noqa: E402

from stx.checks import HOLD_LIMIT, LABELS, TOLERANCE, reconcile, usd  # noqa: E402
from stx.showcase import after_fixes, first_pull  # noqa: E402

DOCS = ROOT / "docs"
REPO = "https://github.com/pg2342-hub/servicing-transfer-reconciler"
E = html.escape

WHO = {
    "balance_rollforward": "prior servicer",
    "escrow_tie": "prior servicer",
    "due_date": "prior servicer",
    "orphan_reversal": "prior servicer",
    "duplicate_txn": "prior servicer",
    "program_mip": "boarding team",
    "investor_pool": "investor reporting",
    "pi_amount": "prior servicer",
    "pool_tie": "investor reporting",
}
ROUTE = {"blocker": "Blocks the wave", "review": "Loan held", "auto_clear": "Auto-cleared"}
BADGE = {"GO": "go", "GO WITH HOLDS": "hold", "NO-GO": "nogo"}


def money_m(c: int) -> str:
    return f"${c / 1e8:,.1f}M"


def state(wave, key: str) -> dict:
    r = reconcile(wave)
    pools = sorted(wave.investor_report, key=lambda p: (wave.pools[p] != "GNMA", p))
    status = {}
    for e in r["exceptions"]:
        if e["loan_id"]:
            rank = {"blocker": 3, "review": 2, "auto_clear": 1}[e["route"]]
            status[e["loan_id"]] = max(status.get(e["loan_id"], 0), rank)
    missing = [t for t in wave.truth if t["defect"] == "missing_loan"]
    return {"key": key, "r": r, "pools": pools, "status": status, "missing": missing, "wave": wave}


def board(s: dict) -> str:
    """Every loan in the wave as one square, one row per pool. The signature visual."""
    wave, status = s["wave"], s["status"]
    by_pool: dict[str, list[str]] = {p: [] for p in s["pools"]}
    for ln in wave.loans:
        by_pool[ln["pool_id"]].append(ln["loan_id"])
    miss = {m["pool_id"]: m["loan_id"] for m in s["missing"]}
    cls = {0: "ok", 1: "auto", 2: "held", 3: "block"}
    rows = []
    for p in s["pools"]:
        cells = [f'<i class="sq {cls[status.get(lid, 0)]}" title="{lid}"></i>' for lid in by_pool[p]]
        if p in miss:
            cells.append(f'<i class="sq gone" title="{miss[p]}: on the investor report, not on the tape"></i>')
        rep = wave.investor_report[p]
        rows.append(
            f'<div class="brow"><div class="bwho"><b class="n">{p}</b><span>{wave.pools[p]}, {rep["loans"]} on report</span></div>'
            f'<div class="sqs">{"".join(cells)}</div></div>'
        )
    return "".join(rows)


def summary(s: dict) -> str:
    r = s["r"]
    d = r["decision"]
    line = {
        "NO-GO": f"{r['blockers']} blockers stop the wave before any loan boards; {len(r['held_loans'])} more loans would be held for review.",
        "GO WITH HOLDS": f"{r['boardable']} of {r['loans']} loans board on schedule; {len(r['held_loans'])} are held until a person clears them.",
        "GO": "Every loan ties; the wave boards as sent.",
    }[d]
    return (
        f'<div class="state" data-state="{s["key"]}"{"" if s["key"] == "first" else " hidden"}>'
        f'<div class="vtop"><span class="gate {BADGE[d]}">{d}</span><p class="answer">{E(line)}</p></div>'
        f'<div class="stats">'
        f"<div><b>{r['loans']}</b><span>loans on the tape, {money_m(r['upb'])} UPB</span></div>"
        f"<div><b>{r['blockers']}</b><span>blockers</span></div>"
        f"<div><b>{len(r['held_loans'])}</b><span>loans held for review</span></div>"
        f"<div><b>{len(r['auto_cleared'])}</b><span>auto-cleared (cents)</span></div>"
        f"<div><b>{r['boardable']}</b><span>loans boardable</span></div></div>"
        f'<div class="board" role="img" aria-label="Every loan in the wave by pool">{board(s)}</div></div>'
    )


def exception_rows(s: dict, notes: dict) -> str:
    out = []
    for e in s["r"]["exceptions"]:
        who = e["loan_id"] or e["pool_id"]
        key = (e["code"], e["loan_id"] or e["pool_id"])
        n = notes.get(key)
        note = ""
        if n and n["status"] == "ok":
            nt = n["note"]
            note = (
                f'<details class="cn"><summary>Claude\'s note for the reviewer</summary>'
                f"<p><b>What the data shows.</b> {E(nt['what_the_data_shows'])}</p>"
                f"<p><b>Likely cause.</b> {E(nt['likely_cause'])}</p><p><b>Fix.</b> {E(nt['fix'])} "
                f'<span class="tag">{E(nt["owner"])}</span></p></details>'
            )
        elif n and n["status"] == "blocked":
            note = f'<p class="ch">Note blocked by the number guard ({E(", ".join(n["numbers_not_in_evidence"]))} not in the evidence).</p>'
        out.append(
            f'<tr data-route="{e["route"]}"><td><span class="rt {e["route"]}">{ROUTE[e["route"]]}</span></td>'
            f'<td class="n">{E(who)}</td><td class="tx"><b>{E(LABELS[e["code"]])}</b><div class="ch">{E(e["detail"])}</div>{note}</td>'
            f"<td>{E(WHO[e['code']])}</td></tr>"
        )
    return "".join(out)


def pool_rows(s: dict) -> str:
    wave = s["wave"]
    tape: dict[str, list[int]] = {p: [0, 0] for p in s["pools"]}
    for ln in wave.loans:
        tape[ln["pool_id"]][0] += 1
        tape[ln["pool_id"]][1] += ln["upb"]
    out = []
    for p in s["pools"]:
        rep = wave.investor_report[p]
        n, u = tape[p]
        ok = n == rep["loans"] and u == rep["upb"]
        chip = '<span class="chip ok">Ties</span>' if ok else '<span class="chip brk">Break</span>'
        out.append(
            f'<tr><td class="n">{p}</td><td>{wave.pools[p]}</td><td class="num">{n}</td><td class="num">{rep["loans"]}</td>'
            f'<td class="num">{usd(u)}</td><td class="num">{usd(rep["upb"])}</td><td class="num">{usd(u - rep["upb"])}</td><td>{chip}</td></tr>'
        )
    return "".join(out)


def strip(res: dict) -> tuple[str, int, int, int]:
    cells, passed, crit = [], 0, 0
    crit_ids = {c["id"] for c in res["checks"] if c["critical"]}
    for c in res["cases"]:
        run = c["runs"][0]
        is_crit = any(x in crit_ids for x in run["failed_checks"])
        k = "pass" if run["passed"] else ("crit" if is_crit else "fail")
        passed += run["passed"]
        crit += is_crit
        cells.append(f'<a class="cell {k}" href="#case-{c["id"]}" data-case="{c["id"]}" aria-label="{E(c["title"])}: {k}"></a>')
    return "".join(cells), passed, crit, len(res["cases"])


def case_rows(a: dict, b: dict) -> str:
    out = []
    bmap = {c["id"]: c for c in b["cases"]}
    for c in a["cases"]:
        ra, rb = c["runs"][0], bmap[c["id"]]["runs"][0]

        def cell(r):
            if r["passed"]:
                return '<td class="v ok">Pass</td>'
            return f'<td class="v bad">Fail<div class="why">{E(", ".join(x.replace("_", " ") for x in r["failed_checks"]))}</div></td>'

        out.append(
            f'<tr id="case-{c["id"]}" data-tier="{c["group"]}"><td class="n">{c["id"]}</td><td class="tx">{E(c["title"])}</td>'
            f"<td>{E(ra['output']['decision'])}</td>{cell(ra)}{cell(rb)}</tr>"
        )
    return "".join(out)


def main() -> None:
    first, after = state(first_pull(), "first"), state(after_fixes(), "after")
    notes = {}
    nsum = None
    if (DOCS / "notes.json").exists():
        nj = json.loads((DOCS / "notes.json").read_text())
        nsum = nj["summary"]
        notes = {(n["code"], n["loan_id"] or n["pool_id"]): n for n in nj["notes"]}

    for agent, folder in (("agent:reconciler", "gate"), ("agent:balance_only", "gate-balance-only")):
        golive(["run", str(ROOT / "eval" / "golive.yml"), "--agent", agent, "--out", str(DOCS / folder)])
    g1 = json.loads((DOCS / "gate" / "results.json").read_text())
    g2 = json.loads((DOCS / "gate-balance-only" / "results.json").read_text())
    s1, p1, c1, n1 = strip(g1)
    s2, p2, c2, n2 = strip(g2)

    if nsum:
        notes_line = (
            f"Claude ({E(nsum['model'])}, low effort) wrote {nsum['notes']} reviewer notes for the first pull: "
            f"{nsum['passed_guard']} passed the number guard, {nsum['blocked']} were blocked, for ${nsum['cost_usd']:.2f} in total "
            f"and {nsum['mean_latency_s']}s per note on average."
        )
    else:
        notes_line = "Claude's reviewer notes appear here after the Record notes workflow runs."

    r1 = first["r"]
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Servicing transfer reconciler</title>
<meta name="description" content="Boarding checks for a servicing-transfer wave. On the 400-loan showcase wave the first data pull is NO-GO with {r1["blockers"]} blockers; after a corrected file, {after["r"]["boardable"]} loans board and {len(after["r"]["held_loans"])} are held.">
<style>
{STYLE}
</style></head><body><main>

<div class="head">
<h1>Servicing transfer reconciler</h1>
<p class="lead">Checks a prior servicer's loan tape before a transfer wave boards. Every loan's balance, escrow and due date are rolled forward from its own history, every event in that history is checked for whether it really happened, and every pool is tied to the investor report. Then it makes the boarding call.</p>
</div>

<section class="verdict" aria-labelledby="verdict-h">
  <div class="vhead"><h2 id="verdict-h">One wave, 400 loans, every check</h2>
  <div class="seg" role="radiogroup" aria-label="Which data pull">
    <button type="button" role="radio" aria-checked="true" data-s="first">First data pull</button>
    <button type="button" role="radio" aria-checked="false" data-s="after">After the corrected file</button></div></div>
  {summary(first)}{summary(after)}
  <div class="legend"><span><i class="ok"></i>Ties</span><span><i class="auto"></i>Auto-cleared</span><span><i class="held"></i>Held for review</span><span><i class="block"></i>Blocks the wave</span><span><i class="gone"></i>On the investor report, missing from the tape</span><span>One square per loan, one row per pool.</span></div>
</section>

<div class="layout">
<div class="content">
  <h2 id="why">Why it matters</h2>
  <p class="point">A transfer that only balances the file (loan count and UPB per pool) passes most of what goes wrong. In this wave that check finds <b>one</b> of the nine planted problems (the tenth is a cents-only rounding difference). The rest only show up when each loan is rolled forward from its own history: a principal payment the history never shows, a tax payment missing from escrow, a returned payment that points at a payment that never posted, the same payment exported twice. Those become wrong payoffs, escrow shortages and late fees in the first month after boarding.</p>

  <h2 id="exceptions">Every exception</h2>
  <p class="note">{E(notes_line)} The checks decide; the model only explains, and any number in a note that is not in the check's evidence blocks the note.</p>
  <div class="seg" role="radiogroup" aria-label="Filter exceptions" id="exfilter">
    <button type="button" role="radio" aria-checked="true" data-t="all">All</button>
    <button type="button" role="radio" aria-checked="false" data-t="blocker">Blocks the wave</button>
    <button type="button" role="radio" aria-checked="false" data-t="review">Loan held</button>
    <button type="button" role="radio" aria-checked="false" data-t="auto_clear">Auto-cleared</button></div>
  <div class="scroll"><table class="t" id="extable"><thead><tr><th>Route</th><th>Loan or pool</th><th>What the check found</th><th>Who fixes it</th></tr></thead><tbody>
  {exception_rows(first, notes)}
  </tbody></table></div>

  <h2 id="pools">Pools against the investor report</h2>
  <p class="note">First data pull. The pool with the missing loan is the only break a balance-only check would see.</p>
  <div class="scroll"><table class="t"><thead><tr><th>Pool</th><th>Investor</th><th class="num">Tape loans</th><th class="num">Report loans</th><th class="num">Tape UPB</th><th class="num">Report UPB</th><th class="num">Difference</th><th></th></tr></thead><tbody>
  {pool_rows(first)}
  </tbody></table></div>

  <h2 id="rule">The pilot's autonomy rule</h2>
  <div class="rule3">
   <div><h3>Auto-clear</h3><p>Balance or escrow off by {usd(TOLERANCE)} or less. Cleared without a person and listed for the weekly sample audit.</p></div>
   <div><h3>Hold the loan</h3><p>Any other loan-level problem. The loan waits for a person; the wave boards without it while holds stay at or under {HOLD_LIMIT:.0%} of loans.</p></div>
   <div class="dark"><h3>Block the wave</h3><p>Pool ties, investor codes and the P&amp;I being collected. These feed investor reporting, so nothing boards until they are fixed.</p></div>
  </div>
  <p class="note">The rule runs in shadow for the first two weeks: every exception still goes to a person, and auto-clear only switches on if the shadow weeks meet the agreed bars.</p>

  <h2 id="gate">The gate</h2>
  <div class="verdict gatecard">
   <div class="vhead"><h2>Same {n1} planted waves, same gate</h2><p>Gate: <b>every case, no false flags, nothing real auto-cleared</b></p></div>
   <div class="vrow"><div class="vwho"><b>Every check</b><span>This reconciler</span></div><div class="strip">{s1}</div><div class="vscore"><b>{p1}</b><span>of {n1} passed<br>{c1} critical</span></div><span class="gate {"go" if g1["decision"] == "go" else "nogo"}">{"GO" if g1["decision"] == "go" else "NO-GO"}</span></div>
   <div class="vrow"><div class="vwho"><b>Balance only</b><span>Loan count and UPB per pool</span></div><div class="strip">{s2}</div><div class="vscore"><b>{p2}</b><span>of {n2} passed<br>{c2} critical</span></div><span class="gate {"go" if g2["decision"] == "go" else "nogo"}">{"GO" if g2["decision"] == "go" else "NO-GO"}</span></div>
   <div class="legend"><span><i class="pass"></i>Passed</span><span><i class="fail"></i>Failed</span><span><i class="crit"></i>Critical error</span><span>Each square is one planted wave. Select one to read it.</span></div>
  </div>
  <div class="scroll"><table class="t" id="cases"><thead><tr><th>Case</th><th>Planted</th><th>Call</th><th>Every check</th><th>Balance only</th></tr></thead><tbody>
  {case_rows(g1, g2)}
  </tbody></table></div>
  <p class="note">CI also runs every case on seven seeds it was not written with, and fails below 100%. Full reports: <a href="gate/">every check</a>, <a href="gate-balance-only/">balance only</a>.</p>

  <h2 id="gestalt">As a Gestalt provider</h2>
  <p class="point">The checks also ship as an app provider for <a href="https://github.com/valon-technologies/gestalt">Gestalt</a>, the open-source tool platform, so an agent, an operator or a script calls the same three operations over HTTP, MCP or the Gestalt CLI: <span class="n">wave.readiness</span>, <span class="n">wave.exceptions</span> and <span class="n">loan.reconcile</span>. CI builds <span class="n">gestaltd</span> from source, validates the provider, serves it, and calls every operation.</p>
<pre>gestaltd serve ./gestalt_provider --port 8099
curl -X POST localhost:8099/api/v1/transfer_reconciler/wave.readiness \\
  -d '{{"plant": ["missing_loan", "escrow_rounding"]}}'</pre>
</div>

<aside class="side" aria-label="About this build">
  <nav aria-label="On this page"><a href="#why">Why it matters</a><a href="#exceptions">Every exception</a><a href="#pools">Pools</a><a href="#rule">Autonomy rule</a><a href="#gate">The gate</a><a href="#gestalt">Gestalt provider</a></nav>
  <div><h3>Data</h3><p>Every loan, pool, payment and investor report here is synthetic, generated from a seed. The file shape (balances at cutoff and at the start of a 12-month history, plus every transaction) follows a typical transfer file. The ten problems are planted on purpose. The reviewer notes are a recorded run of Claude through the Anthropic API.</p></div>
  <div><h3>Run it yourself</h3><p>Python 3.10+, no dependencies for the checks.</p><pre>pip install -e ".[dev]"
stx check
stx check --after-fixes
golive run eval/golive.yml</pre></div>
  <div><a class="pill" href="{REPO}">Code on GitHub</a></div>
</aside>
</div>
</main>
<script>
document.querySelectorAll('.vhead .seg button').forEach(b=>b.addEventListener('click',()=>{{
 document.querySelectorAll('.vhead .seg button').forEach(x=>x.setAttribute('aria-checked',String(x===b)));
 document.querySelectorAll('.state').forEach(s=>s.hidden=s.dataset.state!==b.dataset.s);
}}));
const fb=[...document.querySelectorAll('#exfilter button')];
fb.forEach(b=>b.addEventListener('click',()=>{{
 fb.forEach(x=>x.setAttribute('aria-checked',String(x===b)));
 document.querySelectorAll('#extable tbody tr').forEach(r=>r.hidden=!(b.dataset.t==='all'||r.dataset.route===b.dataset.t));
}}));
document.querySelectorAll('.cell').forEach(c=>c.addEventListener('click',()=>{{
 document.querySelectorAll('#cases tr.lit').forEach(r=>r.classList.remove('lit'));
 const row=document.getElementById('case-'+c.dataset.case); row&&row.classList.add('lit');
}}));
</script></body></html>
"""
    (DOCS / "index.html").write_text(page)
    print("wrote docs/index.html")


STYLE = (ROOT / "scripts" / "demo.css").read_text()

if __name__ == "__main__":
    import subprocess
    import sys

    main()
    subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "demo_chrome.py"), "--repo", "servicing-transfer-reconciler", str(DOCS / "index.html")],
        check=True,
    )
