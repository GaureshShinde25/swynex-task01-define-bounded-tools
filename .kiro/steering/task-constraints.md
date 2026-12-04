---
inclusion: always
---

# Task Constraints

## Project Guardrails

This steering file enforces the following constraints for all interactions with this project:

### 1. Read-Only Protection for Raw Data
- **Never modify files in `data/raw/`**
- The `data/raw/` directory contains original, untouched input files
- All processing and transformations must output to `data/processed/`

### 2. Input Validation
- **Never silently replace missing or empty input values**
- All input validation must be explicit and fail loudly
- Use Pydantic models to enforce schema validation
- Document all assumptions about input data

### 3. Local Sandbox Execution Only
- **Zero external API calls or credentials**
- All operations must run in a local, offline environment
- No network requests, no cloud services, no external dependencies beyond pip packages
- All data processing must be reproducible locally

### 4. Technology Stack
- **Python 3.11+**
- **Pydantic v2** for schema validation and tool contracts
- **pytest** for testing and validation suites
- Follow type hints and static typing best practices
