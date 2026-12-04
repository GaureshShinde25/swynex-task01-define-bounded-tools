# swynex-task01-bounded-tools

## Overview

A local, sandbox-first framework for building and validating **bounded tools** with strict input/output contracts. All tool calls are enforced through Pydantic v2 schemas and a policy-enforcement router. No external API calls or credentials are required.

**Key constraints:**
- Raw input data in `data/raw/` is never modified.
- Missing or empty inputs are never silently substituted.
- All execution is local — zero network calls.
- Python 3.11+ with Pydantic v2 and pytest.

---

## Directory Structure

```
swynex-task01-bounded-tools/
├── .kiro/
│   └── steering/
│       └── task-constraints.md   # Always-on guardrails for the project
├── data/
│   ├── raw/                      # Original input files (read-only, never modified)
│   └── processed/                # Working datasets and tool outputs
├── src/
│   ├── __init__.py
│   ├── schemas.py                # Pydantic v2 tool contract models
│   ├── tools.py                  # Bounded tool implementations
│   └── router.py                 # Policy enforcement and triage engine
├── tests/
│   ├── __init__.py
│   └── test_validation.py        # Pytest validation suite
├── docs/
│   └── TOOL_CONTRACT.md          # Full tool contract specification
├── .gitignore
├── requirements.txt
├── validation-template.csv       # Template for defining field validation rules
└── README.md
```

---

## Input Assumptions

- Input files placed in `data/raw/` are assumed to be the original, unmodified source of truth.
- All fields in input data must match the schema defined in `src/schemas.py`.
- Required fields must be present and non-empty; the system will not substitute defaults.
- Supported file formats: CSV (additional formats added as schemas are defined).

---

## Setup & Reproducibility

**Prerequisites:** Python 3.11 or later.

```bash
# 1. Create a virtual environment
python -m venv .venv

# 2. Activate it
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Verify setup by running the test suite
pytest tests/ -v
```

All steps run entirely offline. No environment variables or credentials are needed.

---

## Workflow

1. **Place raw input files** into `data/raw/`. These files will never be modified.
2. **Define schemas** in `src/schemas.py` to match your input structure.
3. **Implement tools** in `src/tools.py`, following the contracts in `docs/TOOL_CONTRACT.md`.
4. **Register tool routes** in `src/router.py` with appropriate pre/post guardrails.
5. **Write tests** in `tests/test_validation.py` to cover schema validation and guardrail enforcement.
6. **Run the pipeline** and find all outputs in `data/processed/`.

---

## Limitations

- **Local sandbox only:** This framework is not designed for networked or cloud deployments.
- **No silent defaults:** All schemas are strict; partial or malformed inputs fail loudly.
- **No authentication layer:** Credential management is out of scope.
- **Single-machine execution:** No distributed processing support.
- **CSV-first:** Initial implementation targets CSV input; other formats require additional schema work.
