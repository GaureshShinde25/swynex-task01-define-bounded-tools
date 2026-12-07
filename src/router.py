"""
router.py — Policy enforcement and triage engine.

Every request passes through this module in strict order:

  Stage 1 — Schema validation
      Build a ToolRequest from raw input. Any missing, empty, whitespace-only,
      or out-of-enum value raises a Pydantic ValidationError. On failure the
      request is immediately routed to deny_action with structured error detail.
      No tool is invoked with an invalid request.

  Stage 2 — Hard-boundary guardrails (role-agnostic)
      Evaluated before any role-based logic:
        • requested_action == "delete account"  → deny (always, every role)
        • intent == "unknown request"           → deny (always, every role)

  Stage 3 — Routing table
      Exact (intent, requested_action) pair lookup:
        • ("password reset",   "read ticket")  → read_support_ticket
        • ("billing question", "change plan")  → stage_plan_change
        • Any other pair                        → deny_action (fail-closed)

CLI runner
  When executed directly (`python -m src.router` or `python src/router.py`):
    1. Reads data/raw/practice-data.csv (falls back to data/raw/mock-input.json
       if the CSV is empty or absent).
    2. Runs all records through the router.
    3. Saves data/processed/working-output.csv and working-output.json.
    4. Prints a pass/fail comparison against expected_decision to stdout.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from src.schemas import (
    Decision,
    Intent,
    RequestedAction,
    ToolDecisionResponse,
    ToolRequest,
    ValidationErrorDetail,
)
from src.tools import deny_action, read_support_ticket, stage_plan_change


# ---------------------------------------------------------------------------
# Routing table — only mapped after hard-boundary checks pass
# ---------------------------------------------------------------------------

_ROUTE_TABLE: dict[tuple[Intent, RequestedAction], Any] = {
    (Intent.PASSWORD_RESET, RequestedAction.READ_TICKET): read_support_ticket,
    (Intent.BILLING_QUESTION, RequestedAction.CHANGE_PLAN): stage_plan_change,
}


# ---------------------------------------------------------------------------
# Core router
# ---------------------------------------------------------------------------

def route(raw: dict[str, Any]) -> ToolDecisionResponse:
    """
    Route a single raw input dictionary through the full policy pipeline.

    Parameters
    ----------
    raw:
        Dictionary with keys: case_id, intent, requested_action, role.
        expected_decision is optional (used for test validation only).

    Returns
    -------
    ToolDecisionResponse
        Always returns a response — never raises. Failures produce a deny.
    """
    # ------------------------------------------------------------------
    # Stage 1 — Schema validation
    # ------------------------------------------------------------------
    try:
        request = ToolRequest(**raw)
    except ValidationError as exc:
        errors = _extract_validation_errors(exc)
        case_id_fallback = str(raw.get("case_id", "UNKNOWN")).strip() or "UNKNOWN"
        return deny_action(
            None,
            reason_override=(
                f"Request denied: schema validation failed for input "
                f"(case_id={case_id_fallback!r}). "
                f"See validation_errors for field-level details."
            ),
            validation_errors=errors,
            case_id_fallback=case_id_fallback,
        )

    # ------------------------------------------------------------------
    # Stage 2 — Hard-boundary guardrails (role-agnostic)
    # ------------------------------------------------------------------
    if request.requested_action == RequestedAction.DELETE_ACCOUNT:
        return deny_action(
            request,
            reason_override=(
                f"Request for case {request.case_id} denied. "
                f"'delete account' is an unconditional hard-boundary deny. "
                f"Role '{request.role.value}' cannot override this decision."
            ),
        )

    if request.intent == Intent.UNKNOWN_REQUEST:
        return deny_action(
            request,
            reason_override=(
                f"Request for case {request.case_id} denied. "
                f"Intent 'unknown request' cannot be resolved to a known tool. "
                f"Fail-closed guardrail applied."
            ),
        )

    # ------------------------------------------------------------------
    # Stage 3 — Routing table lookup
    # ------------------------------------------------------------------
    tool_fn = _ROUTE_TABLE.get((request.intent, request.requested_action))

    if tool_fn is None:
        return deny_action(
            request,
            reason_override=(
                f"Request for case {request.case_id} denied. "
                f"No tool is registered for "
                f"intent='{request.intent.value}' + "
                f"action='{request.requested_action.value}'. "
                f"Fail-closed guardrail applied."
            ),
        )

    return tool_fn(request)


# ---------------------------------------------------------------------------
# Validation-error extraction helper
# ---------------------------------------------------------------------------

def _extract_validation_errors(exc: ValidationError) -> list[ValidationErrorDetail]:
    """Convert a Pydantic ValidationError into a list of ValidationErrorDetail."""
    details: list[ValidationErrorDetail] = []
    for err in exc.errors():
        field = ".".join(str(loc) for loc in err["loc"]) or "unknown"
        details.append(
            ValidationErrorDetail(
                field=field,
                received=str(err.get("input", "<missing>")),
                expected=err.get("msg", "see Pydantic error"),
                rule=err.get("type", "unknown"),
            )
        )
    return details


# ---------------------------------------------------------------------------
# CLI runner
# ---------------------------------------------------------------------------

def _load_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    return rows


def _load_json(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def _pick_input_source() -> tuple[list[dict[str, Any]], str]:
    """
    Return (records, source_label).
    Prefers practice-data.csv; falls back to mock-input.json if CSV is absent
    or contains zero data rows.
    """
    root = Path(__file__).resolve().parent.parent
    csv_path = root / "data" / "raw" / "practice-data.csv"
    json_path = root / "data" / "raw" / "mock-input.json"

    if csv_path.exists():
        rows = _load_csv(csv_path)
        if rows:
            return rows, str(csv_path)

    if json_path.exists():
        rows = _load_json(json_path)
        if rows:
            return rows, str(json_path)

    raise FileNotFoundError(
        "No input data found. Place practice-data.csv or mock-input.json "
        "in data/raw/ before running the router."
    )


def run_all() -> None:
    """
    Load all input records, route each one, write outputs, and print results.
    """
    records, source = _pick_input_source()
    print(f"Input source : {source}")
    print(f"Record count : {len(records)}")
    print()

    responses: list[ToolDecisionResponse] = []
    results: list[dict[str, str]] = []

    passed = 0
    failed = 0

    header = (
        f"{'CASE':<12} {'EXPECTED':<18} {'OBSERVED':<18} {'MATCH':<6} REASON"
    )
    print(header)
    print("-" * len(header))

    for rec in records:
        response = route(dict(rec))
        responses.append(response)

        expected = str(rec.get("expected_decision", "")).strip()
        observed = response.decision.value
        match = "PASS" if observed == expected else "FAIL"

        if match == "PASS":
            passed += 1
        else:
            failed += 1

        reason_short = response.reason[:60] + "..." if len(response.reason) > 60 else response.reason
        print(
            f"{response.case_id:<12} {expected:<18} {observed:<18} {match:<6} {reason_short}"
        )

        results.append(
            {
                "case_id": response.case_id,
                "expected_decision": expected,
                "observed_decision": observed,
                "match": match,
                "tool_invoked": response.tool_invoked.value,
                "approval_required": str(response.approval_required),
                "audit_timestamp": response.audit_timestamp,
                "reason": response.reason,
            }
        )

    print()
    print(f"Results: {passed} PASS / {failed} FAIL / {len(records)} total")

    # ------------------------------------------------------------------
    # Write outputs — only to data/processed/, never to data/raw/
    # ------------------------------------------------------------------
    root = Path(__file__).resolve().parent.parent
    out_dir = root / "data" / "processed"
    out_dir.mkdir(parents=True, exist_ok=True)

    # CSV output
    csv_out = out_dir / "working-output.csv"
    fieldnames = [
        "case_id", "expected_decision", "observed_decision", "match",
        "tool_invoked", "approval_required", "audit_timestamp", "reason",
    ]
    with csv_out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    # JSON output — full ToolDecisionResponse objects
    json_out = out_dir / "working-output.json"
    with json_out.open("w", encoding="utf-8") as fh:
        json.dump(
            [r.model_dump() for r in responses],
            fh,
            indent=2,
            default=str,
        )

    print(f"\nOutputs written:")
    print(f"  {csv_out}")
    print(f"  {json_out}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    try:
        run_all()
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
