"""Gestalt app provider for the servicing-transfer reconciler.

Exposes the boarding checks as Gestalt operations, so an agent or an operator can call them over
HTTP, MCP or the Gestalt CLI with one operation model:

- wave.readiness   run every check on a wave and return the go / no-go call
- wave.exceptions  list exceptions, filtered by route (blocker, review, auto_clear) or check code
- loan.reconcile   reconcile one loan and show the evidence behind each exception

Waves come from the built-in synthetic generator (a seed and the problems to plant), so the provider
runs with no credentials and no customer data.
"""

from __future__ import annotations

from typing import Any

import gestalt

from stx.checks import reconcile
from stx.data import DEFECTS, build

PLANTS = sorted(DEFECTS)


class WaveInput(gestalt.Model):
    seed: int = gestalt.field(description="Seed for the synthetic wave", default=2026, required=False)
    loans: int = gestalt.field(description="Number of loans in the wave", default=400, required=False)
    plant: list[str] = gestalt.field(
        description=f"Problems to plant, one per name. Any of: {', '.join(PLANTS)}",
        default_factory=list,
        required=False,
    )


class ExceptionsInput(WaveInput):
    route: str = gestalt.field(description="blocker, review or auto_clear; empty for all", default="", required=False)
    code: str = gestalt.field(description="Check code, for example escrow_tie; empty for all", default="", required=False)


class LoanInput(WaveInput):
    loan_id: str = gestalt.field(description="Loan id, for example L000340", default="", required=True)


def _wave(input: WaveInput) -> Any:
    unknown = [p for p in input.plant if p not in DEFECTS]
    if unknown:
        raise ValueError(f"unknown problem(s): {', '.join(unknown)}; choose from {', '.join(PLANTS)}")
    if not 1 <= input.loans <= 5000:
        raise ValueError("loans must be between 1 and 5000")
    return build({"seed": input.seed, "loans": input.loans, "defects": [{"type": p} for p in input.plant]})


def _bad(msg: str) -> gestalt.Response[dict[str, Any]]:
    return gestalt.Response(status=400, body={"error": msg})


@gestalt.operation(id="wave.readiness", method="POST", description="Run the boarding checks on a wave and return the go / no-go call")
def wave_readiness(input: WaveInput, req: gestalt.Request) -> dict[str, Any] | gestalt.Response[dict[str, Any]]:
    try:
        wave = _wave(input)
    except ValueError as err:
        return _bad(str(err))
    r = reconcile(wave)
    counts: dict[str, int] = {}
    for e in r["exceptions"]:
        counts[e["code"]] = counts.get(e["code"], 0) + 1
    return {
        "decision": r["decision"],
        "loans": r["loans"],
        "blockers": r["blockers"],
        "held_loans": r["held_loans"],
        "auto_cleared": len(r["auto_cleared"]),
        "boardable_loans": r["boardable"],
        "exceptions_by_check": counts,
    }


@gestalt.operation(id="wave.exceptions", method="POST", description="List a wave's exceptions, optionally filtered by route or check")
def wave_exceptions(input: ExceptionsInput, req: gestalt.Request) -> dict[str, Any] | gestalt.Response[dict[str, Any]]:
    try:
        wave = _wave(input)
    except ValueError as err:
        return _bad(str(err))
    ex = reconcile(wave)["exceptions"]
    if input.route:
        ex = [e for e in ex if e["route"] == input.route]
    if input.code:
        ex = [e for e in ex if e["code"] == input.code]
    return {"count": len(ex), "exceptions": ex}


@gestalt.operation(id="loan.reconcile", method="POST", description="Reconcile one loan and return the evidence behind each exception")
def loan_reconcile(input: LoanInput, req: gestalt.Request) -> dict[str, Any] | gestalt.Response[dict[str, Any]]:
    try:
        wave = _wave(input)
    except ValueError as err:
        return _bad(str(err))
    if not input.loan_id:
        return _bad("loan_id is required")
    loan = next((ln for ln in wave.loans if ln["loan_id"] == input.loan_id), None)
    if loan is None:
        return gestalt.Response(status=404, body={"error": f"{input.loan_id} is not on this wave's tape"})
    ex = [e for e in reconcile(wave)["exceptions"] if e["loan_id"] == input.loan_id]
    return {"loan": loan, "clean": not ex, "exceptions": ex}
