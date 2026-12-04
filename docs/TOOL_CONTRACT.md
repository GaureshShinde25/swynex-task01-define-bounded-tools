# Tool Contract Specification

## Overview

This document defines the **Tool Contract** for the swynex-task01-bounded-tools project. All tools in this system operate under strict constraints to ensure safety, predictability, and reproducibility in a local sandbox environment.

**Core Principles:**
- **Explicit validation**: All inputs and outputs are validated against Pydantic v2 schemas.
- **Local-only execution**: Zero external API calls or network requests.
- **Read-only raw data**: Original input files in `data/raw/` are never modified.
- **Fail-loud semantics**: Missing or invalid inputs raise explicit errors; no silent substitutions.

---

## Read-Only Tools

Tools in this category **only read data** and never modify the filesystem.

### Tool: `inspect_dataset`
**Purpose:** Load and inspect a dataset from `data/raw/` or `data/processed/` without modification.

**Input Schema:**
- `file_path` (str): Path to the dataset file (relative to workspace root).
- `validate_schema` (bool): Whether to validate against a known schema.

**Output Schema:**
- `row_count` (int): Number of rows in the dataset.
- `column_names` (list[str]): Column names.
- `validation_errors` (list[str]): Schema validation errors, if any.

**Guardrails:**
- Must not modify the input file.
- Must not write to the filesystem.

---

## Approval-Bounded Tools

Tools in this category **modify data** but require explicit validation and operate only within `data/processed/`.

### Tool: `transform_dataset`
**Purpose:** Apply a transformation to a dataset and write the result to `data/processed/`.

**Input Schema:**
- `input_path` (str): Path to the input dataset (relative to workspace root).
- `output_path` (str): Path to write the transformed dataset (must be within `data/processed/`).
- `transformation_type` (str): Type of transformation (e.g., "normalize", "filter", "aggregate").
- `parameters` (dict): Transformation-specific parameters.

**Output Schema:**
- `output_path` (str): Path to the written output file.
- `rows_processed` (int): Number of rows processed.
- `rows_written` (int): Number of rows written to output.

**Guardrails:**
- Input path must exist and be readable.
- Output path must be within `data/processed/`; writes to `data/raw/` are forbidden.
- If `input_path` references `data/raw/`, the tool must only read, never write to it.

---

## Explicit Deny Guardrails

The following operations are **explicitly forbidden** and will be rejected by the router before any tool is invoked:

1. **Modifying `data/raw/`:** Any write operation (create, update, delete) to files in `data/raw/` is blocked.
2. **External network requests:** No HTTP calls, API requests, or network I/O of any kind.
3. **Silent input substitution:** If a required input field is missing or empty, the tool must raise an error; it must not substitute a default value without explicit user consent.
4. **Credential usage:** No API keys, tokens, or credentials may be used or required.

---

## Schema Definitions

All schemas are defined in `src/schemas.py` using **Pydantic v2** with the following conventions:

- **Explicit types:** Every field has a clear type annotation (Python 3.11+ syntax).
- **No implicit None:** Optional fields must be explicitly marked as `Optional[T]` or `T | None`.
- **Custom validators:** Use Pydantic `@field_validator` or `@model_validator` to enforce business rules.
- **Fail-loud:** Validators raise `ValueError` or `ValidationError` on invalid input.

### Example Schema

```python
from pydantic import BaseModel, Field, field_validator

class InspectDatasetInput(BaseModel):
    """Input schema for inspect_dataset tool."""
    file_path: str = Field(..., description="Path to dataset file")
    validate_schema: bool = Field(default=False, description="Enable schema validation")
    
    @field_validator("file_path")
    @classmethod
    def path_must_exist(cls, v: str) -> str:
        from pathlib import Path
        if not Path(v).exists():
            raise ValueError(f"File not found: {v}")
        return v
```

---

## Enforcement

All tool requests are routed through `src/router.py`, which:
1. Validates the input against the tool's Pydantic schema.
2. Applies pre-execution guardrails (e.g., path checks).
3. Invokes the tool implementation from `src/tools.py`.
4. Validates the output against the tool's output schema.
5. Logs the operation for audit purposes.

**No tool is executed without passing all validation and guardrail checks.**

---

## References

- Pydantic v2 Documentation: https://docs.pydantic.dev/latest/
- Project Steering Constraints: `.kiro/steering/task-constraints.md`
- Test Suite: `tests/test_validation.py`
