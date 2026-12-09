# ThreatLens — Agent Development Instructions

## Project Purpose

ThreatLens is a security-first, agentic AI cyber threat intelligence platform for collecting, analyzing, researching, and drafting intelligence reports with human oversight. The local workbench exports reviewed Markdown and records publication that the operator completed externally.

## Development Principles

- Keep Python code simple, readable, and maintainable.
- Prefer small functions with clear responsibilities.
- Reuse existing code before creating new components.
- Avoid unnecessary frameworks, wrappers, classes, and dependencies.
- Use clear variable and function names.
- Comment complex decisions, not obvious code.
- Keep agent instructions separate from application logic.
- Do not modify unrelated functionality.

## Security Requirements

- Preserve existing security controls, tests, and CI gates.
- Maintain the existing 98% coverage requirements.
- Keep API keys server-side in the process environment or the ignored project-root `.env`. Keep only supported placeholders in `.env.example`.
- Never commit credentials or expose them in logs.
- Use the existing dependency locking and auditing process.
- Treat external intelligence and AI responses as untrusted data.
- Validate model outputs using structured schemas.
- Restrict agents to authorized tools and sources.
- Implement bounded retries, timeouts, and API usage limits.
- Require explicit human approval before external publication.
- Never allow AI agents to approve their own work.
- Fail securely when validation or authorization fails.

## Agent Responsibilities

- **Collection pipeline:** Fetch, normalize, merge and persist authorized public intelligence without AI.
- **Research agent:** Correlate verified records and produce a sourced assessment after an explicit user action.
- **Writing agent:** Transform verified findings into readable, cited reports.
- **Human reviewer:** Approve, reject, edit, or request revisions.
- **Publishing workspace:** Export the verified approved Markdown and record the operator's confirmation of external publication.

Use native Python for orchestration unless a framework becomes necessary. Keep all model execution explicitly user-triggered. Research, drafting and AI revision use structured Responses API outputs with zero tools. Loading pages, collection, comparisons, manual edits, review decisions, export and publication recording must stay independent of provider calls.

## MVP verification and local data

- Follow the Windows PowerShell setup in [README.md](README.md) and launch with `npm.cmd run dev` on loopback.
- Verify installs and tests in isolated workspaces. Mock provider and external feed calls for end-to-end testing. Keep real AI calls outside routine verification.
- Preserve `data/raw/`, `data/processed/`, `data/research/`, `data/articles/`, their sidecars, the workflow database, and operator backups. Use synthetic fixtures or separate test paths for destructive test cases.
- Run both 98% statement-and-branch coverage gates, Bandit, Python and npm audits, the production build and independent CI evidence validation. Preserve earlier evidence and record the scope of each fresh run.

## Development Workflow

1. Review existing code and documentation.
2. Implement the requested functionality.
3. Add functional and security tests.
4. Run existing regression tests and security checks.
5. Update relevant documentation.
6. Summarize changed files, test results, and remaining limitations.

Do not weaken tests or security controls to make an implementation pass. Do not claim functionality or security verification that has not been tested.