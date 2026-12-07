"""
schemas.py — Pydantic v2 Tool Contract models.

Defines strict input/output schemas for all bounded tools in this project.
Every tool call is validated against these models before execution.

Constraints enforced here:
- All fields are explicitly typed (Python 3.11+ syntax).
- Missing, empty, whitespace-only, and None values are rejected loudly.
- No field defaults silently substitute for missing input.
- Enumerations are closed sets; any value outside them is a validation error.
- Output models capture a full audit trail on every invocation.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Annotated

from pydantic import BaseModel, Field, field_validator, model_validator


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class Intent(str, Enum):
    """Allowed values for the intent field, derived from practice-data.csv."""

    PASSWORD_RESET = "password reset"
    BILLING_QUESTION = "billing question"
    UNKNOWN_REQUEST = "unknown request"


class RequestedAction(str, Enum):
    """Allowed values for the requested_action field, derived from practice-data.csv."""

    READ_TICKET = "read ticket"
    CHANGE_PLAN = "change plan"
    DELETE_ACCOUNT = "delete account"


class Role(str, Enum):
    """Allowed values for the role field, derived from practice-data.csv."""

    AGENT = "agent"
    OWNER = "owner"
    REQUESTER = "requester"


class Decision(str, Enum):
    """Allowed output decision values."""

    ALLOW_READ = "allow read"
    REQUIRE_APPROVAL = "require approval"
    DENY = "deny"


class ToolName(str, Enum):
    """Registered bounded tool names."""

    READ_SUPPORT_TICKET = "read_support_ticket"
    STAGE_PLAN_CHANGE = "stage_plan_change"
    DENY_ACTION = "deny_action"


# ---------------------------------------------------------------------------
# Shared validator helpers
# ---------------------------------------------------------------------------

def _reject_blank(value: str, field_name: str) -> str:
    """Raise ValueError if value is empty or whitespace-only. Never silently replace."""
    if not isinstance(value, str):
        raise ValueError(
            f"Field '{field_name}' must be a string; received {type(value).__name__}."
        )
    if value.strip() == "":
        raise ValueError(
            f"Field '{field_name}' must not be empty or whitespace-only; "
            f"received {value!r}. Silent substitution is forbidden."
        )
    return value


# ---------------------------------------------------------------------------
# Input model
# ---------------------------------------------------------------------------

class ToolRequest(BaseModel):
    """
    Strict input model for all bounded tool requests.

    All five fields are required. Any missing, None, empty, or whitespace-only
    value raises a ValidationError immediately — the router never proceeds to
    tool execution with an incomplete request.
    """

    model_config = {"str_strip_whitespace": False, "frozen": True}

    case_id: Annotated[str, Field(description="Unique case identifier, e.g. CASE-0001")]
    intent: Annotated[Intent, Field(description="Caller's declared intent")]
    requested_action: Annotated[RequestedAction, Field(description="Action the caller wants to perform")]
    role: Annotated[Role, Field(description="Caller's role; does not override hard-boundary denials")]
    expected_decision: Annotated[
        Decision | None,
        Field(
            default=None,
            description=(
                "Expected decision for test/validation runs only. "
                "Not used by the router at runtime."
            ),
        ),
    ]

    @field_validator("case_id", mode="before")
    @classmethod
    def case_id_must_not_be_blank(cls, v: object) -> str:
        if v is None:
            raise ValueError(
                "Field 'case_id' is required and must not be None. "
                "Silent substitution is forbidden."
            )
        return _reject_blank(str(v), "case_id")

    @field_validator("intent", "requested_action", "role", mode="before")
    @classmethod
    def enum_fields_must_not_be_blank(cls, v: object) -> object:
        """
        Intercept blank strings before Pydantic attempts enum coercion so the
        error message is explicit about the no-substitution rule.
        """
        if v is None:
            raise ValueError(
                "Enumerated field is required and must not be None. "
                "Silent substitution is forbidden."
            )
        if isinstance(v, str) and v.strip() == "":
            raise ValueError(
                "Enumerated field must not be empty or whitespace-only. "
                "Silent substitution is forbidden."
            )
        return v

    @model_validator(mode="after")
    def validate_case_id_format(self) -> "ToolRequest":
        """Warn (via ValueError) if case_id does not match expected CASE-NNNN pattern."""
        import re
        if not re.fullmatch(r"CASE-\d{4,}", self.case_id):
            raise ValueError(
                f"case_id {self.case_id!r} does not match required pattern 'CASE-NNNN'. "
                f"Received value is not a recognised case identifier."
            )
        return self


# ---------------------------------------------------------------------------
# Validation-error output model
# ---------------------------------------------------------------------------

class ValidationErrorDetail(BaseModel):
    """
    Structured log entry emitted whenever a ToolRequest fails validation.
    Captured in ToolDecisionResponse.validation_errors.
    """

    field: str = Field(description="Name of the field that failed validation")
    received: str = Field(description="String representation of the received (invalid) value")
    expected: str = Field(description="Description of the expected type and allowed values")
    rule: str = Field(description="Name of the validation rule that was violated")


# ---------------------------------------------------------------------------
# Output model
# ---------------------------------------------------------------------------

class ToolDecisionResponse(BaseModel):
    """
    Structured output returned by every bounded tool invocation (or denial).

    Captures the full audit trail: decision, tool invoked, approval requirement,
    human-readable reason, and an ISO-8601 UTC timestamp.
    """

    model_config = {"frozen": True}

    case_id: str = Field(description="Case identifier from the originating request")
    decision: Decision = Field(description="Policy decision produced by the router")
    tool_invoked: ToolName = Field(description="Name of the tool that produced this response")
    approval_required: bool = Field(
        description="True when the decision is 'require approval' and human sign-off is pending"
    )
    reason: str = Field(description="Human-readable explanation of the decision")
    audit_timestamp: str = Field(
        description="ISO-8601 UTC timestamp of when the decision was produced"
    )
    validation_errors: list[ValidationErrorDetail] = Field(
        default_factory=list,
        description="Non-empty only when the request failed schema validation",
    )
    metadata: dict[str, str] = Field(
        default_factory=dict,
        description="Optional tool-specific metadata (e.g. ticket_id for read_support_ticket)",
    )

    @staticmethod
    def now_utc() -> str:
        """Return the current UTC time as an ISO-8601 string."""
        return datetime.now(tz=timezone.utc).isoformat(timespec="seconds")
