# Development log

## 2026-12-11 — Initial MVP

Added local stdio adapter, deterministic read-only role policy, synthetic fixtures, bounded identifier checks, per-process rate limiting, sanitized audit decisions, policy unit tests and a protocol smoke test.

Verification status: tests authored; execution evidence not yet recorded. No production certification, remote authentication, or human-approved write workflow is claimed.

Next: execute tests in a clean Python 3.12 environment, record dependency versions and negotiated protocol, then add CI and dependency audit.
