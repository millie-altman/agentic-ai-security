# ThreatLens — Agent Development Instructions

## Project Purpose

ThreatLens is a security-first, agentic AI cyber threat intelligence platform for collecting, analyzing, researching, writing, and publishing intelligence reports with human oversight.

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
- Store API keys in environment variables.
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

- **Research agent:** Collect, correlate, and analyze authorized intelligence with evidence.
- **Writing agent:** Transform verified findings into readable, cited reports.
- **Human reviewer:** Approve, reject, edit, or request revisions.
- **Publishing agent:** Export or publish explicitly approved content.

Use native Python for orchestration unless a framework becomes necessary.

## Development Workflow

1. Review existing code and documentation.
2. Implement the requested functionality.
3. Add functional and security tests.
4. Run existing regression tests and security checks.
5. Update relevant documentation.
6. Summarize changed files, test results, and remaining limitations.

Do not weaken tests or security controls to make an implementation pass. Do not claim functionality or security verification that has not been tested.