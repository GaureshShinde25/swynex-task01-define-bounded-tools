"""
schemas.py — Pydantic Tool Contract models.

Defines the input/output schemas for all bounded tools in this project.
Every tool call is validated against these models before execution.

Constraints enforced here:
- All fields are explicitly typed (Python 3.11+ syntax).
- Missing or empty values are never silently coerced; validators raise loudly.
- No optional fields default to None without an explicit business justification.
"""
