"""The two reconciliations the gate compares, called with each case's scenario."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from stx.checks import reconcile  # noqa: E402
from stx.data import build  # noqa: E402


def reconciler(scenario: dict) -> dict:
    """Every boarding check: loan-level roll-forwards, events, program rules, and pool ties."""
    wave = build(scenario)
    return reconcile(wave) | {"truth": wave.truth}


def balance_only(scenario: dict) -> dict:
    """A conversion that only balances the file: loan counts and UPB per pool against the investor report."""
    wave = build(scenario)
    return reconcile(wave, pool_checks_only=True) | {"truth": wave.truth}
