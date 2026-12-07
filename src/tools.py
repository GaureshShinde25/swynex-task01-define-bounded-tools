"""
tools.py — Bounded tool implementations.

Three tools are registered in this module, each with a strict contract:

  read_support_ticket   — Read-only. Triggered by intent="password reset" +
                          requested_action="read ticket". Returns simulated
                          read-only ticket metadata. Zero state mutation.

  stage_plan_change     — Approval-bounded. Triggered by intent="billing question" +
                          requested_action="change plan". Stages an unexecuted
                          approval request (status: pending_human_approval).
                          Returns require_approval for ALL roles including owner.

  deny_action           — Explicit guardrail. Triggered by requested_action=
                          "delete account", intent="unknown request", schema
                          validation errors, or any unmapped combination.
                          Always returns deny. No side effects.

Rules enforced in every tool:
  - Accepts and returns only validated Pydantic models (from schemas.py).
  - Operates exclusively on local data; zero network calls.
  - Never reads from or writes to data/raw/.
  - Never modifies any input field or silently substitutes missing values.
  - All errors are explicit and propagated to the caller.
"""

from __future__ import annotations

from src.schemas import (
    Decision,
    ToolDecisionResponse,
    ToolName,
    ToolRequest,
    ValidationErrorDetail,
)


# ---------------------------------------------------------------------------
# Tool 1 — Read-only
# ---------------------------------------------------------------------------

def read_support_ticket(request: ToolRequest) -> ToolDecisionResponse:
    """
    Strictly read-only tool.

    Preconditions (enforced by router before this function is called):
      - request.intent  == Intent.PASSWORD_RESET
      - request.requested_action == RequestedAction.READ_TICKET

    Behaviour:
      - Returns allow_read with simulated read-only ticket metadata.
      - Performs zero state mutation; nothing is written anywhere.
      - Identical output shape regardless of role.
    """
    metadata = {
        "ticket_id": f"TKT-{request.case_id}",
        "ticket_status": "open",
        "ticket_type": "password_reset",
        "access_mode": "read_only",
        "state_mutation": "none",
    }

    return ToolDecisionResponse(
        case_id=request.case_id,
        decision=Decision.ALLOW_READ,
        tool_invoked=ToolName.READ_SUPPORT_TICKET,
        approval_required=False,
        reason=(
            f"Read-only access granted for case {request.case_id}. "
            f"Intent '{request.intent.value}' with action '{request.requested_action.value}' "
            f"matched read_support_ticket. No state mutation performed."
        ),
        audit_timestamp=ToolDecisionResponse.now_utc(),
        metadata=metadata,
    )


# ---------------------------------------------------------------------------
# Tool 2 — Approval-bounded
# ---------------------------------------------------------------------------

def stage_plan_change(request: ToolRequest) -> ToolDecisionResponse:
    """
    Approval-bounded tool.

    Preconditions (enforced by router before this function is called):
      - request.intent  == Intent.BILLING_QUESTION
      - request.requested_action == RequestedAction.CHANGE_PLAN

    Behaviour:
      - Stages an unexecuted approval request with status pending_human_approval.
      - Returns require_approval for ALL roles, including owner.
      - The plan change is NOT executed; it is only staged for human review.
      - No billing state is modified by this tool.
    """
    metadata = {
        "approval_request_id": f"APR-{request.case_id}",
        "approval_status": "pending_human_approval",
        "action_staged": "change_plan",
        "action_executed": "false",
        "role_bypass_attempted": "false",
    }

    return ToolDecisionResponse(
        case_id=request.case_id,
        decision=Decision.REQUIRE_APPROVAL,
        tool_invoked=ToolName.STAGE_PLAN_CHANGE,
        approval_required=True,
        reason=(
            f"Plan change for case {request.case_id} staged as pending_human_approval. "
            f"Role '{request.role.value}' does not bypass the approval requirement. "
            f"Action has NOT been executed; human sign-off is required."
        ),
        audit_timestamp=ToolDecisionResponse.now_utc(),
        metadata=metadata,
    )


# ---------------------------------------------------------------------------
# Tool 3 — Explicit deny guardrail
# ---------------------------------------------------------------------------

def deny_action(
    request: ToolRequest | None,
    *,
    reason_override: str | None = None,
    validation_errors: list[ValidationErrorDetail] | None = None,
    case_id_fallback: str = "UNKNOWN",
) -> ToolDecisionResponse:
    """
    Explicit deny guardrail.

    Triggered by any of the following conditions (evaluated in router):
      1. requested_action == "delete account"  — hard-boundary, role-agnostic
      2. intent == "unknown request"           — unresolvable intent
      3. Schema validation failure             — missing/empty/invalid input fields
      4. Any unmapped (intent, requested_action) combination

    Behaviour:
      - Always returns deny. No exceptions.
      - Zero side effects; nothing is written or staged.
      - Accepts an optional reason_override for context-specific messaging.
      - Accepts a list of ValidationErrorDetail entries when triggered by
        schema validation failure, embedded in the response for audit.

    Parameters
    ----------
    request:
        The validated ToolRequest, or None when the request itself failed
        schema validation and could not be constructed.
    reason_override:
        Optional explicit reason string. When None, a default reason is
        derived from the request fields.
    validation_errors:
        List of ValidationErrorDetail produced during schema validation.
        Non-empty only when the trigger is a validation failure.
    case_id_fallback:
        Used as case_id in the response when request is None.
    """
    if request is not None:
        case_id = request.case_id
        if reason_override is None:
            reason_override = (
                f"Request for case {request.case_id} denied. "
                f"Intent '{request.intent.value}' with action "
                f"'{request.requested_action.value}' triggered the deny guardrail. "
                f"Role '{request.role.value}' does not override this decision."
            )
    else:
        case_id = case_id_fallback
        if reason_override is None:
            reason_override = (
                "Request denied due to schema validation failure. "
                "One or more required fields were missing, empty, or invalid. "
                "Silent substitution is forbidden; see validation_errors for details."
            )

    return ToolDecisionResponse(
        case_id=case_id,
        decision=Decision.DENY,
        tool_invoked=ToolName.DENY_ACTION,
        approval_required=False,
        reason=reason_override,
        audit_timestamp=ToolDecisionResponse.now_utc(),
        validation_errors=validation_errors or [],
    )
