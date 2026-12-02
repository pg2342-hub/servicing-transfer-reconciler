# servicing-transfer-reconciler

[![CI](https://github.com/pg2342-hub/servicing-transfer-reconciler/actions/workflows/ci.yml/badge.svg)](https://github.com/pg2342-hub/servicing-transfer-reconciler/actions/workflows/ci.yml)

Demo page: https://pranavgudise.dev/servicing-transfer-reconciler/ (the showcase wave in both states, every exception, the pool tie-out, the gate, and the Gestalt provider; no install needed)

Check a prior servicer's loan tape before a mortgage servicing-transfer wave boards, and make the boarding call.

Most conversions balance the file: loan count and UPB per pool against the investor report. That passes most of what goes wrong. This repo rolls every loan forward from its own history and checks that every event in that history really happened, then ties the pools.

## What it checks

| Check | Catches |
|---|---|
| `balance_rollforward` | Opening UPB less principal applied does not equal the tape UPB (a curtailment the history never shows) |
| `escrow_tie` | Opening escrow plus net escrow activity does not equal the tape escrow (a tax or insurance payment missing from the history) |
| `due_date` | Opening next due date plus installments paid does not equal the tape next due date |
| `orphan_reversal` | A returned-payment reversal that points at a payment not in the history |
| `duplicate_txn` | The same payment exported twice |
| `program_mip` | An FHA loan boarded with no monthly mortgage insurance premium |
| `pi_amount` | The note rate on the tape does not produce the P&I being collected |
| `investor_pool` | The investor code disagrees with the pool the loan sits in |
| `pool_tie` | Loan count or UPB per pool does not match the investor report |

## The boarding call and the autonomy rule

- **Auto-clear**: a balance or escrow difference of $1.00 or less. Cleared without a person, listed for the weekly sample audit.
- **Hold the loan**: any other loan-level problem. The wave boards without the loan while holds stay at or under 2% of the wave.
- **Block the wave**: `pool_tie`, `investor_pool`, `pi_amount`. These feed investor reporting, so nothing boards until they are fixed.

The call is `GO`, `GO WITH HOLDS`, or `NO-GO`.

## Reviewer notes from Claude

`stx/explain.py` has Claude (`claude-opus-5-5`, low effort, structured output) write the note a reviewer reads for each held or blocking exception: what the data shows, the likely cause, the fix, and who owns it. The checks decide; the model only explains. A guard compares every number in the note with the check's evidence and blocks any note that contains a number the evidence does not. The **Record notes** workflow runs it with the repo's API key and saves the run (tokens, cost, latency, guard result) to `docs/notes.json` for the demo page.

## The eval

`eval/` holds 27 planted waves (200 to 500 loans each), scored with [golive-gate](https://github.com/pg2342-hub/golive-gate):

| Group | Cases | What a correct reconciliation must do |
|---|---|---|
| single | 18 | Find the one planted problem on the right loan or pool, route it right, and make the right call |
| rounding | 3 | Auto-clear cents-only escrow differences without holding the loan |
| mixed | 3 | Handle several problems at once, including the 2% hold limit |
| control | 3 | Flag nothing on a clean wave |

The gate: every case, and zero critical failures. The critical checks are missing a planted problem, auto-clearing a real one, and flagging a loan where nothing was planted.

```
golive run eval/golive.yml                               # every check: GO, 27 of 27
golive run eval/golive.yml --agent agent:balance_only    # count and UPB per pool only: NO-GO, 5 of 27
python scripts/seed_sweep.py                             # the 27 cases on seven seeds they were not written with: 189 of 189
```

## Gestalt provider

`gestalt_provider/` packages the checks as an app provider for [Gestalt](https://github.com/valon-technologies/gestalt), so an agent or an operator can call them over HTTP, MCP or the Gestalt CLI:

| Operation | Does |
|---|---|
| `wave.readiness` | Runs every check and returns the call, the counts, and the held loans |
| `wave.exceptions` | Lists exceptions, filtered by route or check |
| `loan.reconcile` | Reconciles one loan and returns the evidence behind each exception |

```
cd gestalt_provider && uv sync --frozen && cd ..
gestaltd serve ./gestalt_provider --port 8099
curl -X POST localhost:8099/api/v1/transfer_reconciler/wave.readiness -d '{"plant": ["missing_loan", "escrow_rounding"]}'
```

CI builds `gestaltd` from source at a pinned commit, validates the provider, serves it, and calls every operation over HTTP.

## Run it

```
pip install -e ".[dev]"
pytest -q
stx check                 # the showcase wave, first data pull
stx check --after-fixes   # after the prior servicer's corrected file
python scripts/build_demo.py && python scripts/demo_chrome.py docs/index.html --repo servicing-transfer-reconciler
```

## Limits

- All data is synthetic, generated from a seed: loans, pools, payments, escrow disbursements and investor reports are made up. The file shape (balances at cutoff and at the start of a 12-month history window, plus every transaction in the window) follows a typical transfer file; real files differ by servicing system.
- Fixed-rate, 30-year, monthly-pay loans only. ARMs, modifications, forbearance, bankruptcy and foreclosure status are out of scope, and each would add its own checks.
- The escrow check ties the balance; it does not run an escrow analysis.
