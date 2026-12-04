"""
tools.py — Bounded tool implementations.

Each tool function in this module:
- Accepts and returns validated Pydantic models (defined in schemas.py).
- Operates exclusively on local files within data/processed/.
- Never reads from or writes to data/raw/.
- Never makes external network calls.
- Raises explicit errors on invalid or missing input rather than substituting defaults.
"""
