"""The Gestalt provider's operations, called in process (the SDK is installed in the provider's own venv)."""

import importlib.util
import sys
from pathlib import Path

import pytest

gestalt = pytest.importorskip("gestalt")
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("provider", ROOT / "gestalt_provider" / "provider.py")
provider = importlib.util.module_from_spec(spec)
sys.modules["provider"] = provider
spec.loader.exec_module(provider)


def test_readiness():
    out = provider.wave_readiness(provider.WaveInput(plant=["missing_loan"]), gestalt.Request())
    assert out["decision"] == "NO-GO" and out["exceptions_by_check"] == {"pool_tie": 1}


def test_exceptions_filter_and_bad_input():
    out = provider.wave_exceptions(
        provider.ExceptionsInput(plant=["escrow_rounding", "orphan_reversal"], route="review"), gestalt.Request()
    )
    assert out["count"] == 1 and out["exceptions"][0]["code"] == "orphan_reversal"
    bad = provider.wave_readiness(provider.WaveInput(plant=["nope"]), gestalt.Request())
    assert bad.status == 400


def test_loan_reconcile():
    out = provider.loan_reconcile(provider.LoanInput(loan_id="L000001"), gestalt.Request())
    assert out["clean"] is True
    missing = provider.loan_reconcile(provider.LoanInput(loan_id="L999999"), gestalt.Request())
    assert missing.status == 404
