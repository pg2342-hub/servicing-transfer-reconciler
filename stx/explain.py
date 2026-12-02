"""Claude writes the note a person reads when an exception lands in their queue.

The checks decide; the model only explains. Each note says what the data shows, the likely cause, the
fix, and who makes it (prior servicer, boarding team, or investor reporting). A guard then compares every
number in the note with the numbers in the exception's evidence, and a note with any number that is not
in the evidence is blocked and replaced with the plain check text.
"""

from __future__ import annotations

import json
import re
import time

MODEL = "claude-opus-5-5"
PRICE_IN, PRICE_OUT = 4.00, 20.00  # $ per million tokens

SYSTEM = (
    "You write exception notes for a mortgage servicing-transfer boarding team. A deterministic check has "
    "already found the problem; you explain it to the person who has to clear it. Use only the numbers, dates "
    "and ids in the evidence, copied exactly. Do not compute new numbers. Plain sentences, no jargon a "
    "boarding analyst would not use. Keep each field to one or two sentences."
)

SCHEMA = {
    "type": "object",
    "properties": {
        "what_the_data_shows": {"type": "string"},
        "likely_cause": {"type": "string"},
        "fix": {"type": "string"},
        "owner": {"type": "string", "enum": ["prior servicer", "boarding team", "investor reporting"]},
    },
    "required": ["what_the_data_shows", "likely_cause", "fix", "owner"],
    "additionalProperties": False,
}

NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in NUM.findall(text)}


def allowed_numbers(exc: dict) -> set[str]:
    vals = " ".join(str(v) for v in exc["evidence"].values()) + f" {exc['loan_id'] or ''} {exc['pool_id'] or ''} {exc['detail']}"
    allowed = numbers(vals)
    allowed |= {n.lstrip("0") or "0" for n in allowed}  # "06" in a date may be written "6"
    allowed |= {"1", "2", "60"}  # "one", the 2% hold limit and the 60-day transfer window may be named in words or digits
    return allowed


def guard(note: dict, exc: dict) -> list[str]:
    allowed = allowed_numbers(exc)
    text = " ".join(note[k] for k in ("what_the_data_shows", "likely_cause", "fix"))
    return sorted(n for n in numbers(text) if n not in allowed and (n.lstrip("0") or "0") not in allowed)


def write_note(exc: dict, loan: dict | None, client) -> dict:
    payload = {"exception": {k: exc[k] for k in ("code", "label", "route", "detail", "evidence")}}
    if loan:
        payload["loan"] = {k: loan[k] for k in ("loan_id", "investor", "pool_id", "program", "note_rate", "next_due")}
    t0 = time.monotonic()
    resp = client.beta.messages.create(
        model=MODEL,
        max_tokens=2000,
        system=SYSTEM,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": json.dumps(payload, indent=1)}],
    )
    latency = time.monotonic() - t0
    if resp.stop_reason == "refusal":
        return {"status": "refused", "latency_s": round(latency, 2)}
    text = next(b.text for b in resp.content if b.type == "text")
    note = json.loads(text)
    bad = guard(note, exc)
    usage = resp.usage
    cost = usage.input_tokens / 1e6 * PRICE_IN + usage.output_tokens / 1e6 * PRICE_OUT
    return {
        "status": "blocked" if bad else "ok",
        "note": note,
        "numbers_not_in_evidence": bad,
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "cost_usd": round(cost, 5),
        "latency_s": round(latency, 2),
    }
