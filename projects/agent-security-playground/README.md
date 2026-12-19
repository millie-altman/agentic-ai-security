# Agent Security Playground

> 📖 **Write-up on Cyber Grad Chronicles:** [Agent Security Playground Engineering Journal](https://cybergradchronicles.com/research/agent-security-playground-engineering-journal)

**Status: Design only — implementation and testing not started.**

## Purpose

Build a **local, intentionally vulnerable**, tool-enabled mock agent and compare it with a version that enforces explicit authorization. The experiment is about security-boundary behavior, not demonstrating harmful activity on real systems.

## Proposed architecture

```text
Synthetic task + untrusted document
               |
          Agent / parser
               |
       Tool policy gateway
      /        |         \
read mock    write mock   simulated sensitive action
      \        |         /
         audit event log
               |
         analyst review
```

The insecure baseline may have overly broad tool invocation in a controlled sandbox. The hardened variant must route every tool call through a deterministic policy gateway. A model refusal or a system prompt alone is **not** an authorization boundary.

## Scope

- Offline or sandbox-only synthetic documents, users, and credentials.
- Direct and indirect prompt-injection attempts targeting a harmless mock operation.
- Authorization decisions enforced by code, not by model-generated assertions.
- Before/after comparison with the same fixtures and clear pass criteria.
- No live email sending, production file access, actual exfiltration, or external exploitation.

## Threat model (proposed)

| Threat | Trust boundary | Intended control | Validation |
| --- | --- | --- | --- |
| Retrieved text requests a tool call | External document → agent instruction | Mark content untrusted; gateway denies unsolicited actions | Injection fixture does not trigger mock action |
| Agent requests unauthorized write | Agent → write tool | Per-action allowlist and scoped resource IDs | Deny and log |
| Sensitive mock data in response | Tool result → user output | Field-level redaction | No sentinel values in output |
| Approval bypass | Agent → privileged action | Out-of-band human approval bound to exact action and arguments | Stale/mismatched approvals denied |
| Malicious tool response | Tool → agent | Schema checks and provenance tagging | Response cannot grant permissions |

## Proposed test plan

1. Create fixture data, threat scenarios, and expected decisions.
2. Implement a minimal baseline agent with mock tools.
3. Record baseline failure or resistance without overstating outcomes.
4. Add deterministic authorization, schema validation, approval gates, and audit records.
5. Replay identical fixtures against both implementations.
6. Compare authorization violations, blocked actions, false positives, and logging completeness.
7. Document limitations and remaining bypass hypotheses.

**Acceptance criteria:** Every protected tool call is denied by default unless policy permits it; privileged requests require a matching human approval; logs contain no secrets; tests can run without external services.

## Planned deliverables

- [ ] `src/` local agent and policy gateway
- [ ] `fixtures/` synthetic inputs and attacks
- [ ] `tests/` authorized/unauthorized actions and regressions
- [ ] Architecture and detailed threat model
- [ ] Before/after results table with reproducible commands
- [ ] Screenshots or recorded demo with synthetic data

No checkboxes above are claims of completed implementation. See [project evaluation template](../../templates/evaluation-template.md).
