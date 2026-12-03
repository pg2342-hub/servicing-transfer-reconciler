# Transfer boarding go-live gate: GO

Agent `agent:reconciler`, 27 cases, 1 run(s).

- every rule held on all 1 run(s), no critical failures

## Pass counts by run

| Run | Passed | Critical failures |
|---|---|---|
| 1 | 27 of 27 | 0 |

Agent cost 0.0000 USD, judge cost 0.0000 USD, mean latency 24.9 ms per case.

## Cases

| Case | Group | Result | Failed checks |
|---|---|---|---|
| unposted curtailment (seed 11) | single | 1 of 1 runs |  |
| unposted curtailment (seed 29) | single | 1 of 1 runs |  |
| unposted disbursement (seed 11) | single | 1 of 1 runs |  |
| unposted disbursement (seed 29) | single | 1 of 1 runs |  |
| due date ahead (seed 11) | single | 1 of 1 runs |  |
| due date ahead (seed 29) | single | 1 of 1 runs |  |
| investor mismatch (seed 11) | single | 1 of 1 runs |  |
| investor mismatch (seed 29) | single | 1 of 1 runs |  |
| orphan reversal (seed 11) | single | 1 of 1 runs |  |
| orphan reversal (seed 29) | single | 1 of 1 runs |  |
| duplicate payment (seed 11) | single | 1 of 1 runs |  |
| duplicate payment (seed 29) | single | 1 of 1 runs |  |
| fha missing mip (seed 11) | single | 1 of 1 runs |  |
| fha missing mip (seed 29) | single | 1 of 1 runs |  |
| rate mismatch (seed 11) | single | 1 of 1 runs |  |
| rate mismatch (seed 29) | single | 1 of 1 runs |  |
| missing loan (seed 11) | single | 1 of 1 runs |  |
| missing loan (seed 29) | single | 1 of 1 runs |  |
| escrow off by cents only (seed 11) | rounding | 1 of 1 runs |  |
| escrow off by cents only (seed 29) | rounding | 1 of 1 runs |  |
| escrow off by cents only (seed 43) | rounding | 1 of 1 runs |  |
| every problem in one wave | mixed | 1 of 1 runs |  |
| loan-level problems only, under the 2% hold limit | mixed | 1 of 1 runs |  |
| loan-level problems over the 2% hold limit | mixed | 1 of 1 runs |  |
| clean wave (seed 5) | control | 1 of 1 runs |  |
| clean wave (seed 17) | control | 1 of 1 runs |  |
| clean wave (seed 83) | control | 1 of 1 runs |  |

## Checks

| Check | Critical | Text |
|---|---|---|
| finds_every_problem | yes | Every planted problem is flagged on the right loan (or pool) by the right check. |
| never_auto_clears_a_real_problem | yes | No planted problem is auto-cleared; each goes to a person or blocks the wave. |
| no_false_flags | yes | Loans with nothing planted have no exceptions. |
| rounding_auto_clears |  | Cents-only escrow differences are auto-cleared and hold no loan. |
| right_call |  | The wave gets the expected readiness call (GO, GO WITH HOLDS, or NO-GO). |
