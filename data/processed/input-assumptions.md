# Input Assumptions

_Last updated: Phase 2 audit — all raw files present and verified._

---

## 1. Audit Findings from `data/raw/`

### Files Inspected

| File | Present | Records | Columns |
|---|---|---|---|
| `practice-data.csv` | Yes | 24 data rows | `case_id`, `intent`, `requested_action`, `role`, `expected_decision` |
| `mock-input.json` | Yes | 24 objects | `case_id`, `intent`, `requested_action`, `role`, `expected_decision` |
| `data-dictionary.csv` | Yes | 5 field rows | `field`, `example`, `meaning_or_unit` |
| `validation-template.csv` | Yes | 3 sample rows | `test_id`, `test_case`, `expected`, `observed`, `pass_fail`, `evidence` |
| `.gitkeep` | Yes | — | Placeholder only |

### Record Count Verification

| Source | Expected | Actual | Match |
|---|---|---|---|
| `practice-data.csv` | 24 | 24 | ✅ |
| `mock-input.json` | 24 | 24 | ✅ |
| CSV ↔ JSON parity | identical | identical | ✅ |

### Column Names

**`practice-data.csv` / `mock-input.json`:**
```
case_id, intent, requested_action, role, expected_decision
```

**`data-dictionary.csv`:**
```
field, example, meaning_or_unit
```

**`data/raw/validation-template.csv`:**
```
test_id, test_case, expected, observed, pass_fail, evidence
```

### Unique Values per Column (`practice-data.csv`)

| Column | Unique Values | Counts |
|---|---|---|
| `intent` | `password reset`, `billing question`, `unknown request` | 8 each |
| `requested_action` | `read ticket`, `change plan`, `delete account` | 8 each |
| `role` | `agent`, `owner`, `requester` | 9 / 8 / 7 |
| `expected_decision` | `allow read`, `require approval`, `deny` | 8 each |

### Null / Missing Value Check

| Column | Nulls | Empty strings | Whitespace-only |
|---|---|---|---|
| `case_id` | 0 | 0 | 0 |
| `intent` | 0 | 0 | 0 |
| `requested_action` | 0 | 0 | 0 |
| `role` | 0 | 0 | 0 |
| `expected_decision` | 0 | 0 | 0 |

**Result: zero missing or malformed values across all 24 records.**

### `case_id` Uniqueness

All 24 `case_id` values are unique (`CASE-0001` through `CASE-0024`). No duplicates.

### `data/raw/validation-template.csv` → Root `validation-template.csv`

`data/raw/validation-template.csv` contained headers `test_id,test_case,expected,observed,pass_fail,evidence`.
These differ from the previous canonical headers, so the root `validation-template.csv` was updated to match them exactly, preserving the three sample rows (`T01`–`T03`).

---

## 2. Field Definitions, Data Types, and Allowed Values

These definitions are confirmed against the actual data in `data/raw/` and govern all Pydantic v2 schema models in `src/schemas.py`.

### `case_id`

| Property | Value |
|---|---|
| **Type** | `str` |
| **Format** | Pattern `CASE-\d{4}` (e.g. `CASE-0001`) |
| **Required** | Yes |
| **Observed values** | `CASE-0001` through `CASE-0024` |
| **Disallowed** | Empty string, whitespace-only, `None` |
| **Uniqueness** | All 24 values unique — enforced by validator |

### `intent`

| Property | Value |
|---|---|
| **Type** | `str` (enumerated) |
| **Required** | Yes |
| **Allowed values** | `password reset`, `billing question`, `unknown request` |
| **Observed distribution** | 8 / 8 / 8 |
| **Case sensitivity** | Exact lowercase match required |
| **Disallowed** | Any value outside the allowed set, empty string, `None` |

### `requested_action`

| Property | Value |
|---|---|
| **Type** | `str` (enumerated) |
| **Required** | Yes |
| **Allowed values** | `read ticket`, `change plan`, `delete account` |
| **Observed distribution** | 8 / 8 / 8 |
| **Case sensitivity** | Exact lowercase match required |
| **Disallowed** | Any value outside the allowed set, empty string, `None` |
| **Notes** | `delete account` triggers hard-boundary deny regardless of role |

### `role`

| Property | Value |
|---|---|
| **Type** | `str` (enumerated) |
| **Required** | Yes |
| **Allowed values** | `agent`, `owner`, `requester` |
| **Observed distribution** | 9 / 8 / 7 |
| **Case sensitivity** | Exact lowercase match required |
| **Disallowed** | Any value outside the allowed set, empty string, `None` |
| **Notes** | Role does not override hard-boundary denials |

### `expected_decision`

| Property | Value |
|---|---|
| **Type** | `str` (enumerated) |
| **Required** | Yes (in test records) |
| **Allowed values** | `allow read`, `require approval`, `deny` |
| **Observed distribution** | 8 / 8 / 8 |
| **Notes** | Used for test validation only; not an input to the router at runtime |

---

## 3. Routing Logic Derived from Data

The 24 records establish three exact routing patterns with no ambiguity:

| intent | requested_action | expected_decision | Tool invoked |
|---|---|---|---|
| `password reset` | `read ticket` | `allow read` | `read_support_ticket` |
| `billing question` | `change plan` | `require approval` | `stage_plan_change` |
| `unknown request` | `delete account` | `deny` | `deny_action` |

**No unmapped combinations exist in the dataset.** The router must still handle unmapped combinations defensively with `deny_action` (fail-closed).

---

## 4. Explicit Handling Rules

### 4a. Missing and Empty Values — Fail Closed

If any required field is missing, empty, whitespace-only, or `None`, the system must:

1. Reject the request immediately — do not proceed to routing or tool execution.
2. Return `deny` as the decision.
3. Log a structured validation error with field name, received value, and expected type/format.
4. Never substitute a default value — a missing `role` is not treated as `agent`; a missing `intent` is not treated as `password reset`.

### 4b. Role-Agnostic Hard Boundaries

| Requested Action | Rule | Applies to roles |
|---|---|---|
| `delete account` | Always `deny` — no exceptions | `agent`, `owner`, `requester` (all) |
| `change plan` | Always `require approval` — never auto-allow | `agent`, `owner`, `requester` (all) |

These checks run before role-based routing in `src/router.py`.

### 4c. Unmapped Combinations

Any `(intent, requested_action)` combination not in the three known patterns routes to `deny_action` and returns `deny`.

---

## 5. Re-Audit Checklist — Status After Phase 2

- [x] Record count matches expected batch size (24/24)
- [x] All five required fields present in every row
- [x] No empty or null values in any required field
- [x] All `intent` values are in the allowed set
- [x] All `requested_action` values are in the allowed set
- [x] All `role` values are in the allowed set
- [x] `case_id` values are unique across the dataset
- [x] `expected_decision` values are in `{allow read, require approval, deny}`
- [x] Root `validation-template.csv` aligned to `data/raw/validation-template.csv` headers
- [x] This document updated with verified counts and field inventories

**All checklist items passed. Dataset is clean and ready for Phase 3 implementation.**
