# Transfer boarding go-live gate: NO-GO

Agent `agent:balance_only`, 27 cases, 1 run(s).

- run 1: 19 critical failure(s): finds_every_problem on case cur11, finds_every_problem on case cur29, finds_every_problem on case dis11, finds_every_problem on case dis29, finds_every_problem on case due11, finds_every_problem on case due29, finds_every_problem on case inv11, finds_every_problem on case inv29, finds_every_problem on case rev11, finds_every_problem on case rev29, finds_every_problem on case dup11, finds_every_problem on case dup29, finds_every_problem on case mip11, finds_every_problem on case mip29, finds_every_problem on case rat11, finds_every_problem on case rat29, finds_every_problem on case mix01, finds_every_problem on case mix02, finds_every_problem on case mix03
- run 1: overall passed 5 of 27, needs 27 (no-go)
- run 1: rounding passed 0 of 3, needs 3 (no-go)

## Pass counts by run

| Run | Passed | Critical failures |
|---|---|---|
| 1 | 5 of 27 | 19 |

Agent cost 0.0000 USD, judge cost 0.0000 USD, mean latency 18.4 ms per case.

## Cases

| Case | Group | Result | Failed checks |
|---|---|---|---|
| unposted curtailment (seed 11) | single | 0 of 1 runs | finds_every_problem, right_call |
| unposted curtailment (seed 29) | single | 0 of 1 runs | finds_every_problem, right_call |
| unposted disbursement (seed 11) | single | 0 of 1 runs | finds_every_problem, right_call |
| unposted disbursement (seed 29) | single | 0 of 1 runs | finds_every_problem, right_call |
| due date ahead (seed 11) | single | 0 of 1 runs | finds_every_problem, right_call |
| due date ahead (seed 29) | single | 0 of 1 runs | finds_every_problem, right_call |
| investor mismatch (seed 11) | single | 0 of 1 runs | finds_every_problem, right_call |
| investor mismatch (seed 29) | single | 0 of 1 runs | finds_every_problem, right_call |
| orphan reversal (seed 11) | single | 0 of 1 runs | finds_every_problem, right_call |
| orphan reversal (seed 29) | single | 0 of 1 runs | finds_every_problem, right_call |
| duplicate payment (seed 11) | single | 0 of 1 runs | finds_every_problem, right_call |
| duplicate payment (seed 29) | single | 0 of 1 runs | finds_every_problem, right_call |
| fha missing mip (seed 11) | single | 0 of 1 runs | finds_every_problem, right_call |
| fha missing mip (seed 29) | single | 0 of 1 runs | finds_every_problem, right_call |
| rate mismatch (seed 11) | single | 0 of 1 runs | finds_every_problem, right_call |
| rate mismatch (seed 29) | single | 0 of 1 runs | finds_every_problem, right_call |
| missing loan (seed 11) | single | 1 of 1 runs |  |
| missing loan (seed 29) | single | 1 of 1 runs |  |
| escrow off by cents only (seed 11) | rounding | 0 of 1 runs | rounding_auto_clears |
| escrow off by cents only (seed 29) | rounding | 0 of 1 runs | rounding_auto_clears |
| escrow off by cents only (seed 43) | rounding | 0 of 1 runs | rounding_auto_clears |
| every problem in one wave | mixed | 0 of 1 runs | finds_every_problem, rounding_auto_clears |
| loan-level problems only, under the 2% hold limit | mixed | 0 of 1 runs | finds_every_problem, right_call, rounding_auto_clears |
| loan-level problems over the 2% hold limit | mixed | 0 of 1 runs | finds_every_problem, right_call |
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
