# Approach note

RosterIQ models employees as finite-capacity resources eligible for specific brand-process combinations, with primary ownership separated from backup eligibility. A CP-SAT optimizer generates monthly assignments under hard availability, rest, workload, overlap and coverage constraints; when coverage is provably impossible, a diagnostic draft exposes quantified shortages without cancelling approved leave or rest.

A separate deterministic validator evaluates the actual persisted roster after generation and every manual or business-rule change. FastAPI, SQLAlchemy, PostgreSQL and Jinja2 form a modular monolith with five coverage-aware views, impact analysis, validated backup proposals, audit history, exports and optional read-only Groq assistance. This architecture keeps the scheduling explanation inspectable while preserving manager control over changes and publication.
