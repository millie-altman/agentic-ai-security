# Illustrative Risk Assessment — Proposed SOC Investigation Assistant

**Status:** Sample / design exercise only. **Not an assessment of a deployed system.**

**System:** Proposed [Agentic SOC Analyst](../projects/agentic-soc-analyst/README.md)
**Environment:** Synthetic alerts and mock security logs
**Primary objective:** Support human investigation without autonomous containment

## Illustrative system boundaries

- Agent reads authorized mock alerts and intelligence.
- External research text is untrusted.
- Investigative recommendations are drafts, not security actions.
- Case writes and any potential containment remain human-controlled.

## Example risk register

| ID | Scenario | Inherent concern | Proposed controls | Evidence still required | Residual risk |
| --- | --- | --- | --- | --- | --- |
| SOC-01 | Malicious intelligence text causes tool misuse | High | Read-only adapter; external policy enforcement | Injection regression suite | Unknown |
| SOC-02 | Unsupported high-severity conclusion | High | Evidence citations and uncertainty checks; analyst review | Ground-truth evaluation | Unknown |
| SOC-03 | Sensitive data appears in model context or logs | High | Synthetic fixtures, data minimization, redaction | Sentinel tests | Unknown |
| SOC-04 | Agent executes unauthorized containment | High | No containment integration; strict tool allowlist | Negative action tests | Unknown |
| SOC-05 | Incorrect ATT&CK mapping becomes a factual claim | Medium | Distinguish hypotheses from observations | Analyst-labeled test set | Unknown |

**Ratings above are illustrative qualitative concerns, not measured probabilities.** Residual risk remains *unknown* because the proposed controls have not been implemented and tested.

## Review gate

Before any transition from design to tested:
1. Establish data inventory, resource scopes, and decision owners.
2. Implement deterministic access policy and test failure modes.
3. Measure source validity and error rates on labeled synthetic cases.
4. Conduct a human review of generated investigation outputs.
5. Record accepted risks and document an incident/disablement procedure.

See [control matrix](CONTROL-MATRIX.md) and [risk assessment template](../templates/ai-risk-assessment-template.md).
