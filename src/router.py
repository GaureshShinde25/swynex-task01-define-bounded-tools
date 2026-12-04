"""
router.py — Policy enforcement and triage engine.

Responsibilities:
- Route incoming requests to the appropriate bounded tool.
- Apply pre-execution guardrails (read-only path checks, schema validation).
- Apply post-execution guardrails (output validation, audit logging).
- Reject requests that violate project constraints before any tool is invoked.

No request reaches a tool implementation without passing through this module.
"""
