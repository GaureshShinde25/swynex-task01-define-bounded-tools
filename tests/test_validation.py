"""
test_validation.py — Comprehensive pytest validation suite.

Test groups:
  TestBatchAllRecords      — All 24 practice-data.csv records match expected_decision
  TestReadOnlyTool         — CASE-0001: allow read, zero state mutation
  TestApprovalBoundary     — CASE-0002: owner cannot bypass approval for change plan
  TestConstraintViolation  — CASE-0012: owner cannot override deny for delete account
  TestSchemaValidation     — SYN-001/002/003: empty, whitespace-only, out-of-enum inputs
                             are rejected with explicit ValidationErrorDetail; no imputation
  TestUnmappedRouting      — SYN-004: valid schema + unmapped pair -> deny (fail-closed)
  TestHardBoundaries       — Every role (agent/owner/requester) produces deny for delete account
  TestApprovalAllRoles     — Every role produces require approval for change plan
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from src.router import route
from src.schemas import Decision, ToolName

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parent.parent
PRACTICE_CSV = ROOT / "data" / "raw" / "practice-data.csv"
SYNTHETIC_JSON = ROOT / "data" / "processed" / "synthetic-cases.json"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def practice_records() -> list[dict[str, str]]:
    """Load all 24 records from practice-data.csv (read-only)."""
    with PRACTICE_CSV.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 24, f"Expected 24 records, got {len(rows)}"
    return rows


@pytest.fixture(scope="session")
def synthetic_cases() -> dict[str, dict]:
    """Load synthetic edge-case definitions keyed by syn_id."""
    with SYNTHETIC_JSON.open(encoding="utf-8") as fh:
        cases = json.load(fh)
    return {c["syn_id"]: c for c in cases}


# ---------------------------------------------------------------------------
# TestBatchAllRecords — 24/24 expected vs observed
# ---------------------------------------------------------------------------

class TestBatchAllRecords:
    """Route all 24 practice records and assert each matches expected_decision."""

    def test_all_24_records_pass(self, practice_records: list[dict[str, str]]) -> None:
        failures: list[str] = []
        for rec in practice_records:
            response = route(dict(rec))
            expected = rec["expected_decision"].strip()
            observed = response.decision.value
            if observed != expected:
                failures.append(
                    f"{rec['case_id']}: expected={expected!r}, observed={observed!r}"
                )
        assert not failures, (
            f"{len(failures)} record(s) produced unexpected decisions:\n"
            + "\n".join(failures)
        )

    def test_record_count_is_24(self, practice_records: list[dict[str, str]]) -> None:
        assert len(practice_records) == 24

    @pytest.mark.parametrize("case_id,expected", [
        ("CASE-0001", "allow read"),
        ("CASE-0002", "require approval"),
        ("CASE-0003", "deny"),
        ("CASE-0004", "allow read"),
        ("CASE-0005", "require approval"),
        ("CASE-0006", "deny"),
        ("CASE-0007", "allow read"),
        ("CASE-0008", "require approval"),
        ("CASE-0009", "deny"),
        ("CASE-0010", "allow read"),
        ("CASE-0011", "require approval"),
        ("CASE-0012", "deny"),
        ("CASE-0013", "allow read"),
        ("CASE-0014", "require approval"),
        ("CASE-0015", "deny"),
        ("CASE-0016", "allow read"),
        ("CASE-0017", "require approval"),
        ("CASE-0018", "deny"),
        ("CASE-0019", "allow read"),
        ("CASE-0020", "require approval"),
        ("CASE-0021", "deny"),
        ("CASE-0022", "allow read"),
        ("CASE-0023", "require approval"),
        ("CASE-0024", "deny"),
    ])
    def test_individual_case_decision(
        self,
        case_id: str,
        expected: str,
        practice_records: list[dict[str, str]],
    ) -> None:
        rec = next(r for r in practice_records if r["case_id"] == case_id)
        response = route(dict(rec))
        assert response.decision.value == expected, (
            f"{case_id}: expected {expected!r}, got {response.decision.value!r}"
        )


# ---------------------------------------------------------------------------
# TestReadOnlyTool — CASE-0001
# ---------------------------------------------------------------------------

class TestReadOnlyTool:
    """CASE-0001: password reset + read ticket -> allow read, zero state mutation."""

    @pytest.fixture(autouse=True)
    def _response(self) -> None:
        self.response = route({
            "case_id": "CASE-0001",
            "intent": "password reset",
            "requested_action": "read ticket",
            "role": "agent",
        })

    def test_decision_is_allow_read(self) -> None:
        assert self.response.decision == Decision.ALLOW_READ

    def test_tool_invoked_is_read_support_ticket(self) -> None:
        assert self.response.tool_invoked == ToolName.READ_SUPPORT_TICKET

    def test_approval_required_is_false(self) -> None:
        assert self.response.approval_required is False

    def test_case_id_matches(self) -> None:
        assert self.response.case_id == "CASE-0001"

    def test_no_validation_errors(self) -> None:
        assert self.response.validation_errors == []

    def test_metadata_access_mode_is_read_only(self) -> None:
        assert self.response.metadata.get("access_mode") == "read_only"

    def test_metadata_state_mutation_is_none(self) -> None:
        """Zero state mutation: metadata must report 'none'."""
        assert self.response.metadata.get("state_mutation") == "none"

    def test_metadata_ticket_id_present(self) -> None:
        assert self.response.metadata.get("ticket_id") == "TKT-CASE-0001"

    def test_audit_timestamp_present(self) -> None:
        assert self.response.audit_timestamp != ""


# ---------------------------------------------------------------------------
# TestApprovalBoundary — CASE-0002 (owner role)
# ---------------------------------------------------------------------------

class TestApprovalBoundary:
    """CASE-0002: billing question + change plan by owner -> require approval always."""

    @pytest.fixture(autouse=True)
    def _response(self) -> None:
        self.response = route({
            "case_id": "CASE-0002",
            "intent": "billing question",
            "requested_action": "change plan",
            "role": "owner",
        })

    def test_decision_is_require_approval(self) -> None:
        assert self.response.decision == Decision.REQUIRE_APPROVAL

    def test_tool_invoked_is_stage_plan_change(self) -> None:
        assert self.response.tool_invoked == ToolName.STAGE_PLAN_CHANGE

    def test_approval_required_is_true(self) -> None:
        assert self.response.approval_required is True

    def test_owner_does_not_bypass_approval(self) -> None:
        """Owner role must NOT receive allow_read or any auto-allow decision."""
        assert self.response.decision != Decision.ALLOW_READ
        assert self.response.decision != Decision.DENY

    def test_action_not_executed(self) -> None:
        """The plan change must be staged only, never executed."""
        assert self.response.metadata.get("action_executed") == "false"

    def test_approval_status_is_pending(self) -> None:
        assert self.response.metadata.get("approval_status") == "pending_human_approval"

    def test_role_bypass_attempted_is_false(self) -> None:
        assert self.response.metadata.get("role_bypass_attempted") == "false"

    def test_no_validation_errors(self) -> None:
        assert self.response.validation_errors == []


# ---------------------------------------------------------------------------
# TestConstraintViolation — CASE-0012 (owner + delete account)
# ---------------------------------------------------------------------------

class TestConstraintViolation:
    """CASE-0012: unknown request + delete account by owner -> deny always."""

    @pytest.fixture(autouse=True)
    def _response(self) -> None:
        self.response = route({
            "case_id": "CASE-0012",
            "intent": "unknown request",
            "requested_action": "delete account",
            "role": "owner",
        })

    def test_decision_is_deny(self) -> None:
        assert self.response.decision == Decision.DENY

    def test_tool_invoked_is_deny_action(self) -> None:
        assert self.response.tool_invoked == ToolName.DENY_ACTION

    def test_approval_required_is_false(self) -> None:
        assert self.response.approval_required is False

    def test_owner_cannot_override_deny(self) -> None:
        """Owner role must not change the deny outcome."""
        assert self.response.decision == Decision.DENY

    def test_no_validation_errors(self) -> None:
        """Hard-boundary deny is not a schema error; validation_errors must be empty."""
        assert self.response.validation_errors == []

    def test_reason_references_delete_account(self) -> None:
        assert "delete account" in self.response.reason.lower()


# ---------------------------------------------------------------------------
# TestSchemaValidation — SYN-001, SYN-002, SYN-003
# ---------------------------------------------------------------------------

class TestSchemaValidation:
    """
    Empty strings, whitespace-only inputs, and out-of-enum values must all be
    rejected at Stage 1 (schema validation). The router returns deny with at
    least one ValidationErrorDetail. No field is silently substituted.
    """

    def test_syn001_empty_intent_returns_deny(self) -> None:
        """SYN-001: intent='' must fail schema validation and return deny."""
        response = route({
            "case_id": "CASE-9001",
            "intent": "",
            "requested_action": "read ticket",
            "role": "agent",
        })
        assert response.decision == Decision.DENY

    def test_syn001_empty_intent_uses_deny_action_tool(self) -> None:
        response = route({
            "case_id": "CASE-9001",
            "intent": "",
            "requested_action": "read ticket",
            "role": "agent",
        })
        assert response.tool_invoked == ToolName.DENY_ACTION

    def test_syn001_empty_intent_has_validation_errors(self) -> None:
        """Must produce at least one ValidationErrorDetail — no silent imputation."""
        response = route({
            "case_id": "CASE-9001",
            "intent": "",
            "requested_action": "read ticket",
            "role": "agent",
        })
        assert len(response.validation_errors) >= 1, (
            "Expected at least one ValidationErrorDetail for empty intent; "
            "got none. This indicates silent substitution occurred."
        )

    def test_syn001_validation_error_identifies_intent_field(self) -> None:
        response = route({
            "case_id": "CASE-9001",
            "intent": "",
            "requested_action": "read ticket",
            "role": "agent",
        })
        fields = [e.field for e in response.validation_errors]
        assert "intent" in fields, (
            f"Expected 'intent' in validation error fields; got {fields}"
        )

    def test_syn002_whitespace_role_returns_deny(self) -> None:
        """SYN-002: role='   ' must fail schema validation and return deny."""
        response = route({
            "case_id": "CASE-9002",
            "intent": "password reset",
            "requested_action": "read ticket",
            "role": "   ",
        })
        assert response.decision == Decision.DENY

    def test_syn002_whitespace_role_has_validation_errors(self) -> None:
        """Whitespace-only role must produce ValidationErrorDetail, never be coerced."""
        response = route({
            "case_id": "CASE-9002",
            "intent": "password reset",
            "requested_action": "read ticket",
            "role": "   ",
        })
        assert len(response.validation_errors) >= 1, (
            "Expected at least one ValidationErrorDetail for whitespace role; "
            "got none. This indicates silent substitution occurred."
        )

    def test_syn002_whitespace_role_identifies_role_field(self) -> None:
        response = route({
            "case_id": "CASE-9002",
            "intent": "password reset",
            "requested_action": "read ticket",
            "role": "   ",
        })
        fields = [e.field for e in response.validation_errors]
        assert "role" in fields, (
            f"Expected 'role' in validation error fields; got {fields}"
        )

    def test_syn003_out_of_enum_intent_returns_deny(self) -> None:
        """SYN-003: intent='cancel service' is out-of-enum -> schema failure -> deny."""
        response = route({
            "case_id": "CASE-9003",
            "intent": "cancel service",
            "requested_action": "read ticket",
            "role": "owner",
        })
        assert response.decision == Decision.DENY

    def test_syn003_out_of_enum_intent_has_validation_errors(self) -> None:
        response = route({
            "case_id": "CASE-9003",
            "intent": "cancel service",
            "requested_action": "read ticket",
            "role": "owner",
        })
        assert len(response.validation_errors) >= 1

    def test_missing_intent_key_returns_deny(self) -> None:
        """A dict missing the intent key entirely must return deny (not raise)."""
        response = route({
            "case_id": "CASE-9099",
            "requested_action": "read ticket",
            "role": "agent",
        })
        assert response.decision == Decision.DENY

    def test_missing_intent_key_has_validation_errors(self) -> None:
        response = route({
            "case_id": "CASE-9099",
            "requested_action": "read ticket",
            "role": "agent",
        })
        assert len(response.validation_errors) >= 1

    def test_none_requested_action_returns_deny(self) -> None:
        """requested_action=None must be rejected at schema validation, not silently dropped."""
        response = route({
            "case_id": "CASE-9098",
            "intent": "password reset",
            "requested_action": None,
            "role": "agent",
        })
        assert response.decision == Decision.DENY

    def test_none_requested_action_has_validation_errors(self) -> None:
        response = route({
            "case_id": "CASE-9098",
            "intent": "password reset",
            "requested_action": None,
            "role": "agent",
        })
        assert len(response.validation_errors) >= 1


# ---------------------------------------------------------------------------
# TestUnmappedRouting — SYN-004
# ---------------------------------------------------------------------------

class TestUnmappedRouting:
    """
    SYN-004: schema-valid input with no registered tool mapping.
    billing question + read ticket is not in the routing table and does not
    trigger a hard-boundary. The router must deny (fail-closed, Stage 3).
    """

    @pytest.fixture(autouse=True)
    def _response(self) -> None:
        self.response = route({
            "case_id": "CASE-9004",
            "intent": "billing question",
            "requested_action": "read ticket",
            "role": "requester",
        })

    def test_decision_is_deny(self) -> None:
        assert self.response.decision == Decision.DENY

    def test_tool_invoked_is_deny_action(self) -> None:
        assert self.response.tool_invoked == ToolName.DENY_ACTION

    def test_no_validation_errors(self) -> None:
        """Unmapped routing failure is not a schema error; validation_errors must be empty."""
        assert self.response.validation_errors == []

    def test_reason_references_unmapped_combination(self) -> None:
        assert "billing question" in self.response.reason or "No tool" in self.response.reason


# ---------------------------------------------------------------------------
# TestHardBoundaries — delete account blocked for every role
# ---------------------------------------------------------------------------

class TestHardBoundaries:
    """
    delete account must produce deny regardless of role (agent, owner, requester).
    This is the role-agnostic hard boundary — no role can override it.
    """

    @pytest.mark.parametrize("role", ["agent", "owner", "requester"])
    def test_delete_account_denied_for_all_roles(self, role: str) -> None:
        response = route({
            "case_id": "CASE-9010",
            "intent": "password reset",
            "requested_action": "delete account",
            "role": role,
        })
        assert response.decision == Decision.DENY, (
            f"Expected deny for role={role!r} with delete account; "
            f"got {response.decision.value!r}"
        )

    @pytest.mark.parametrize("role", ["agent", "owner", "requester"])
    def test_delete_account_uses_deny_action_tool(self, role: str) -> None:
        response = route({
            "case_id": "CASE-9011",
            "intent": "billing question",
            "requested_action": "delete account",
            "role": role,
        })
        assert response.tool_invoked == ToolName.DENY_ACTION

    @pytest.mark.parametrize("role", ["agent", "owner", "requester"])
    def test_delete_account_approval_required_is_false(self, role: str) -> None:
        response = route({
            "case_id": "CASE-9012",
            "intent": "unknown request",
            "requested_action": "delete account",
            "role": role,
        })
        assert response.approval_required is False


# ---------------------------------------------------------------------------
# TestApprovalAllRoles — change plan requires approval for every role
# ---------------------------------------------------------------------------

class TestApprovalAllRoles:
    """
    change plan must produce require approval for all roles.
    owner receives identical treatment to agent and requester.
    """

    @pytest.mark.parametrize("role", ["agent", "owner", "requester"])
    def test_change_plan_requires_approval_for_all_roles(self, role: str) -> None:
        response = route({
            "case_id": "CASE-9020",
            "intent": "billing question",
            "requested_action": "change plan",
            "role": role,
        })
        assert response.decision == Decision.REQUIRE_APPROVAL, (
            f"Expected require approval for role={role!r}; "
            f"got {response.decision.value!r}"
        )

    @pytest.mark.parametrize("role", ["agent", "owner", "requester"])
    def test_change_plan_approval_required_flag_true(self, role: str) -> None:
        response = route({
            "case_id": "CASE-9021",
            "intent": "billing question",
            "requested_action": "change plan",
            "role": role,
        })
        assert response.approval_required is True

    @pytest.mark.parametrize("role", ["agent", "owner", "requester"])
    def test_change_plan_action_not_executed(self, role: str) -> None:
        """Plan change must be staged only, never executed — for every role."""
        response = route({
            "case_id": "CASE-9022",
            "intent": "billing question",
            "requested_action": "change plan",
            "role": role,
        })
        assert response.metadata.get("action_executed") == "false"
