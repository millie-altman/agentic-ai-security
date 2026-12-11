# AI System Risk Assessment — [System]

**Assessment date:** [date]
**Status:** Proposed / Draft / Reviewed
**Owner:** [owner]
**Version / commit:** [revision]
**Intended users and use:** [scope]
**Out of scope:** [excluded deployments and decisions]

## System profile

| Area | Description |
| --- | --- |
| Models and components | [models, retrieval, orchestrators, tools] |
| External data sources | [sources and licenses] |
| Data classification | [public, internal, confidential] |
| Agent autonomy | [read only, write, external action] |
| Trust boundaries | [user, retrieved content, agent, tool, storage] |
| Human oversight | [which actions require review] |

## Risk register

| ID | Risk scenario | Asset / impact | Likelihood | Impact | Inherent level | Control and owner | Evidence | Residual level |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| AI-001 | [scenario] | [asset / harm] | [L/M/H] | [L/M/H] | [L/M/H] | [control / owner] | [test or document] | [L/M/H or unknown] |

Explain risk-rating rationale and measurement assumptions. **A designed control is not a tested control.**

## Control evaluation

- Authorization and least privilege: [design, implementation, test]
- Source provenance and accuracy: [design, implementation, test]
- Data minimization and retention: [design, implementation, test]
- Logging, monitoring, and response: [design, implementation, test]
- Human approval and appeal: [design, implementation, test]
- Vendor / dependency risks: [design, implementation, test]

## Governance mapping

Map each control to the **specific applicable clause or function** and its revision, without claiming certification. Suggested starting points: [NIST AI RMF](https://www.nist.gov/itl/ai-risk-management-framework), [NIST GenAI Profile](https://www.nist.gov/publications/artificial-intelligence-risk-management-framework-generative-artificial-intelligence), [MITRE ATLAS](https://atlas.mitre.org/), and [OWASP GenAI Security](https://genai.owasp.org/).

## Review and decisions

**Accept / mitigate / transfer / avoid:** [decision]
**Residual risks requiring sign-off:** [list]
**Review date or trigger:** [date/change]
**Evidence gaps:** [missing validation]
