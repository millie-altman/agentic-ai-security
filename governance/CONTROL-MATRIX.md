# Agentic AI Security Control Matrix

**Status:** Reference design. Not an attestation, certification, or evidence of implementation in every project.

| ID | Control objective | Practical requirement | Test / evidence to collect | Candidate project |
| --- | --- | --- | --- | --- |
| GOV-01 | Trusted action authorization | Enforce tool privileges in code outside the model | Denied-action regression tests and policy traces | Secure MCP Server |
| GOV-02 | Separation of instructions and data | Treat retrieval, webpages, and tool outputs as untrusted | Indirect injection fixtures and observed decisions | Agent Security Playground |
| GOV-03 | Human oversight | Require approval for consequential or durable writes | Approval binding/expiry tests and review records | SOC Analyst / MCP |
| GOV-04 | Provenance and traceability | Preserve source URLs, timestamps, record identity, and evidence | Trace from claim to primary record | ThreatLens |
| GOV-05 | Credential and data protection | Restrict secret access and redact logging | Secret scanning, synthetic sentinel tests | All implementations |
| GOV-06 | Operational limits | Bound payload size, rate, cost, and tool execution | Limit / timeout tests | MCP / ThreatLens |
| GOV-07 | Change governance | Record dependency versions and security-relevant changes | CI artifact, scan, changelog | ThreatLens |
| GOV-08 | Failure handling | Fail closed on unauthorized or malformed requests | Negative test suite | All implementations |
| GOV-09 | Output quality | Validate unsupported claims and data classification | Citation accuracy / unsupported claim evaluations | SOC Analyst / ThreatLens |
| GOV-10 | Incident response | Define notification, disablement, and review procedure | Tabletop record or drill | Future project |

## How to use

Copy relevant rows into a project-specific assessment. For each row, mark one of **proposed**, **implemented**, **tested**, or **not applicable**, with evidence URLs and a responsible owner. Never assign tested status based only on the presence of this matrix.

References: [NIST AI RMF](https://www.nist.gov/itl/ai-risk-management-framework), [OWASP GenAI Security Project](https://genai.owasp.org/), [MITRE ATLAS](https://atlas.mitre.org/). These are reference alignments, not a clause-by-clause compliance claim.
