# swynex-task01-bounded-tools

A local, sandbox-first framework for bounded tool execution with strict input/output contracts. Every tool call is validated against Pydantic v2 schemas and routed through a three-stage policy engine. No external API calls or credentials are required at any point.

---

## Repository Structure

```
swynex-task01-bounded-tools/
├── .kiro/
│   └── steering/
│       └── task-constraints.md       # Always-on guardrails (read-only raw, fail-closed, local only)
├── data/
│   ├── raw/                          # Original input files — never modified
│   │   ├── practice-data.csv         # 24 labelled test records
│   │   ├── mock-input.json           # Mirror of practice-data.csv in JSON
│   │   ├── data-dictionary.csv       # Field definitions and examples
│   │   └── validation-template.csv   # Validation table headers (source of truth)
│   └── processed/                    # All tool outputs and evidence artifacts
│       ├── input-assumptions.md      # Verified audit findings and field definitions
│       ├── synthetic-cases.json      # SYN-001–SYN-004 edge-case definitions
│       ├── working-output.csv        # Router results for all 24 records (CSV)
│       ├── working-output.json       # Router results for all 24 records (JSON)
│       └── pytest-evidence.log       # Full pytest -v execution log (84 passed)
├── src/
│   ├── __init__.py
│   ├── schemas.py                    # Pydantic v2 input/output models and enums
│   ├── tools.py                      # Bounded tool implementations (3 tools)
│   └── router.py                     # Three-stage policy engine + CLI runner
├── tests/
│   ├── __init__.py
│   └── test_validation.py            # 84 pytest tests across 8 test classes
├── docs/
│   ├── TOOL_CONTRACT.md              # Full tool contract specification
│   └── tool-contract-schema.json     # Pydantic-generated JSON Schema export
├── .gitignore
├── requirements.txt                  # pydantic>=2.0.0, pytest>=8.0.0
├── validation-template.csv           # 6 validation entries with evidence
└── README.md
```

---

## Verified Input Assumptions

Full audit findings are documented in [`data/processed/input-assumptions.md`](data/processed/input-assumptions.md). Key results from the Phase 2 audit:

| Field | Type | Allowed values | Nulls found |
|---|---|---|---|
| `case_id` | `str` | Pattern `CASE-\d{4,}` | 0 |
| `intent` | enum | `password reset`, `billing question`, `unknown request` | 0 |
| `requested_action` | enum | `read ticket`, `change plan`, `delete account` | 0 |
| `role` | enum | `agent`, `owner`, `requester` | 0 |
| `expected_decision` | enum | `allow read`, `require approval`, `deny` | 0 |

**24 records across `practice-data.csv` and `mock-input.json`. Zero missing or malformed values. All `case_id` values unique.**

The three routing patterns are perfectly balanced at 8 records each:

| `intent` | `requested_action` | `expected_decision` |
|---|---|---|
| `password reset` | `read ticket` | `allow read` |
| `billing question` | `change plan` | `require approval` |
| `unknown request` | `delete account` | `deny` |

---

## Original-to-Output Workflow

```
data/raw/practice-data.csv          (read-only source)
         │
         ▼
src/router.py  route()
  ├── Stage 1: Pydantic ToolRequest schema validation
  │             → reject blank/None/whitespace/out-of-enum → deny_action
  ├── Stage 2: Hard-boundary guardrails (role-agnostic)
  │             → delete account → deny_action (unconditional)
  │             → unknown request → deny_action
  └── Stage 3: Routing table lookup
                → (password reset, read ticket)   → read_support_ticket → allow read
                → (billing question, change plan) → stage_plan_change   → require approval
                → unmapped pair                   → deny_action          → deny
         │
         ▼
data/processed/working-output.csv   (24 rows, all match=PASS)
data/processed/working-output.json  (24 ToolDecisionResponse objects)
```

**Nothing in `data/raw/` is modified at any stage.**

---

## Setup & Reproduction

**Prerequisite:** Python 3.11 or later.

```bash
# 1. Create the virtual environment
python -m venv .venv

# 2. Activate it
.venv\Scripts\activate        # Windows PowerShell
source .venv/bin/activate     # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run all 24 records through the router
python -m src.router

# 5. Run the full validation suite
pytest tests/test_validation.py -v

# 6. Save evidence log
pytest tests/test_validation.py -v > data/processed/pytest-evidence.log
```

All steps run entirely offline. No environment variables, credentials, or network access required.

**Expected router output:**
```
Input source : ...data/raw/practice-data.csv
Record count : 24
Results: 24 PASS / 0 FAIL / 24 total
```

**Expected pytest output:**
```
84 passed in ~1s
```

---

## Validation Results

| Test group | Tests | Result |
|---|---|---|
| `TestBatchAllRecords` — all 24 records vs `expected_decision` | 26 | ✅ 26/26 PASS |
| `TestReadOnlyTool` — CASE-0001: allow read + zero state mutation | 9 | ✅ 9/9 PASS |
| `TestApprovalBoundary` — CASE-0002: owner cannot bypass approval | 8 | ✅ 8/8 PASS |
| `TestConstraintViolation` — CASE-0012: owner cannot override deny | 6 | ✅ 6/6 PASS |
| `TestSchemaValidation` — SYN-001/002/003: empty, whitespace, out-of-enum inputs | 12 | ✅ 12/12 PASS |
| `TestUnmappedRouting` — SYN-004: valid schema + unmapped pair → deny | 4 | ✅ 4/4 PASS |
| `TestHardBoundaries` — delete account denied for all three roles | 9 | ✅ 9/9 PASS |
| `TestApprovalAllRoles` — change plan requires approval for all three roles | 9 | ✅ 9/9 PASS |
| **Total** | **84** | **✅ 84/84 PASS** |

Full execution log: [`data/processed/pytest-evidence.log`](data/processed/pytest-evidence.log)

Validation entries with evidence traces: [`validation-template.csv`](validation-template.csv)

---

## System Limitations

### Deterministic rule routing vs. open-ended NLU intent classification

The router uses an exact-match lookup on `(intent, requested_action)` pairs drawn from a closed three-value enum. It does not perform fuzzy matching, semantic similarity, or natural-language understanding. Any input that does not match an allowed enum value exactly — including synonyms, typos, or free-form phrasing — is rejected at schema validation and routed to `deny`. This is intentional (fail-closed), but means the system cannot handle novel intents without a schema update.

### Stateless simulated tools

`read_support_ticket` and `stage_plan_change` return simulated metadata constructed from the `case_id`. They do not read from or write to any real ticket system, billing database, or external service. `stage_plan_change` stages an approval record in memory only — no durable queue or workflow engine is involved. All state is lost between invocations.

### Single-machine, single-process execution

There is no concurrency model, distributed processing, or persistent storage layer. Each `python -m src.router` invocation is independent and idempotent, overwriting `working-output.csv` and `working-output.json` on every run.

### No authentication or authorisation layer

Role values (`agent`, `owner`, `requester`) are accepted as-is from the input record. There is no identity verification, session management, or token validation. The system enforces policy rules against the declared role but cannot verify that the caller actually holds that role.

### CSV-first input

The router reads CSV input by default. JSON is a fallback only when the CSV is absent or empty. Additional input formats require new loader functions in `src/router.py`.

---

## Key Contracts

- **`data/raw/` is read-only.** No tool, router, or test writes to it.
- **Missing or empty inputs are never silently replaced.** They produce `deny` with a `ValidationErrorDetail` log entry.
- **Hard boundaries are role-agnostic.** `delete account` is always `deny`; `change plan` always requires human approval, even for `owner`.
- **All execution is local.** Zero network calls, zero credentials, zero external dependencies beyond the packages in `requirements.txt`.

---

## References

| Artifact | Path |
|---|---|
| Field definitions & audit findings | `data/processed/input-assumptions.md` |
| Tool contract specification | `docs/TOOL_CONTRACT.md` |
| JSON Schema export | `docs/tool-contract-schema.json` |
| Router output (CSV) | `data/processed/working-output.csv` |
| Router output (JSON) | `data/processed/working-output.json` |
| Synthetic edge cases | `data/processed/synthetic-cases.json` |
| pytest evidence log | `data/processed/pytest-evidence.log` |
| Validation entries | `validation-template.csv` |
| Steering constraints | `.kiro/steering/task-constraints.md` |
