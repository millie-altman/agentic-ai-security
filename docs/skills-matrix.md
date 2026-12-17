# Agentic AI Security Skills Matrix

This skills matrix tracks my development across Agentic AI Engineering, AI Security, AI Red Teaming, AI Governance, cybersecurity engineering, and supporting technical skills.

The purpose is to distinguish between:

* Concepts I have only studied
* Skills I have practiced in guided labs
* Skills I have demonstrated independently
* Skills supported by portfolio evidence# Agentic AI Security Skills Matrix

This skills matrix tracks my development across Agentic AI Engineering, AI Security, AI Red Teaming, AI Governance, cybersecurity engineering, and supporting technical skills.

The purpose is to distinguish between:

* Concepts I have only studied
* Skills I have practiced in guided labs
* Skills I have demonstrated independently
* Skills supported by portfolio evidence

---

**Last reviewed:** December 12, 2026

**Evidence scope:** [ThreatLens](https://github.com/millie-altman/threat-lens) is a local MVP in release preparation. Its AI workflow is operator-driven and tool-free, not an autonomous tool-using agent. The Secure MCP Server is an in-progress, AI-assisted prototype with synthetic data that I am still reviewing. The Agentic SOC Analyst and Agent Security Playground are design-only. The November 28 hosted baseline recorded 351 passing regression tests, 99.30% application combined coverage and 98.67% CI-module combined coverage; these are historical results, not current guarantees.

# Skill Levels

Use the following scale:

| Level | Meaning                           |
| ----- | --------------------------------- |
| 0     | Not Started                       |
| 1     | Awareness                         |
| 2     | Guided Practice                   |
| 3     | Independent Practice              |
| 4     | Portfolio Demonstrated            |
| 5     | Advanced / Repeated Demonstration |

A skill should only reach **Level 4** when there is clear portfolio evidence inside this repository.

---

# Agentic AI Engineering

| Skill                       | Level | Evidence   | Next Step                          |
| --------------------------- | ----: | ---------- | ---------------------------------- |
| Agent architecture | 3 | [Operator-driven research and writing architecture](https://github.com/millie-altman/threat-lens) | Build autonomous agent prototype |
| Agent loops                 |     1 | Coursework | Build simple agent loop            |
| Tool calling                |     1 | Coursework | Complete tool-calling lab          |
| Structured outputs | 4 | [Responses API and Pydantic validation](https://github.com/millie-altman/threat-lens) | Expand schema failure tests |
| Agent orchestration | 3 | [Deterministic collection and editorial workflows](https://github.com/millie-altman/threat-lens) | Build autonomous orchestration |
| Multi-agent systems         |     0 | —          | Build multi-agent experiment       |
| Agent memory                |     0 | —          | Complete memory lab                |
| Retrieval | 3 | [Verified snapshot and CVE evidence selection](https://github.com/millie-altman/threat-lens) | Build semantic retrieval |
| RAG architecture            |     0 | —          | Build controlled RAG example       |
| Human-in-the-loop workflows | 4 | [Revision-bound approval and publication checks](https://github.com/millie-altman/threat-lens) | Test reviewer workflows |
| Agent evaluation | 3 | [Security regression and citation validation](https://github.com/millie-altman/threat-lens) | Evaluate model factual accuracy |
| Agent deployment            |     0 | —          | Deploy controlled application      |
| Model selection | 2 | [Explicit model configuration](https://github.com/millie-altman/threat-lens) | Benchmark models |
| Prompt design | 3 | [Bounded prompts and separated evidence](https://github.com/millie-altman/threat-lens) | Evaluate prompt injection |

---

# Model Context Protocol

| Skill                   | Level | Evidence | Next Step                          |
| ----------------------- | ----: | -------- | ---------------------------------- |
| MCP concepts | 1 | [Secure MCP Server design proposal](../projects/secure-mcp-server/README.md) | Validate against protocol specification |
| MCP clients             |     0 | —        | Build MCP client                   |
| MCP servers             |     0 | —        | Build basic MCP server             |
| Tool discovery          |     0 | —        | Document discovery workflow        |
| MCP permissions | 1 | [Proposed tool and resource scopes](../projects/secure-mcp-server/README.md) | Implement authorization |
| MCP authentication | 1 | [Proposed identity and transport boundary](../projects/secure-mcp-server/README.md) | Implement authentication |
| MCP threat modeling | 1 | [Proposed trust boundaries](../projects/secure-mcp-server/README.md) | Complete formal threat model |
| Malicious MCP testing   |     0 | —        | Build controlled adversarial lab   |
| Secure MCP architecture | 1 | [Design-only server proposal](../projects/secure-mcp-server/README.md) | Implement and test server |

---

# AI Security Fundamentals

| Skill                            | Level | Evidence                            | Next Step                          |
| -------------------------------- | ----: | ----------------------------------- | ---------------------------------- |
| AI attack surface identification | 4 | [STRIDE and AI trust boundaries](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Extend to tool-enabled agents |
| Direct prompt injection          |     1 | Research                            | Perform controlled attack          |
| Indirect prompt injection | 1 | [Untrusted external evidence design](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Run controlled injection tests |
| System prompt extraction         |     0 | —                                   | Test controlled agent              |
| Sensitive data leakage           |     1 | Security background                 | Demonstrate AI-specific example    |
| Excessive agency                 |     1 | Research                            | Build over-permissioned agent      |
| Unauthorized tool use            |     1 | Security background                 | Build tool-abuse test              |
| Insecure output handling | 4 | [Schema, citation and Markdown validation](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Expand adversarial tests |
| Memory poisoning                 |     0 | —                                   | Build memory experiment            |
| RAG poisoning                    |     0 | —                                   | Build poisoned-document lab        |
| Tool-output manipulation         |     0 | —                                   | Build malicious tool-response lab  |
| Agent goal manipulation          |     0 | —                                   | Build adversarial test             |
| Secrets exposure | 4 | [Server-side keys and repository hygiene](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Add secret scanning |
| Secure failure modes | 4 | [Fail-closed validation and verified snapshot fallback](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Expand fault tests |

---

# Secure Agent Engineering

| Skill                   | Level | Evidence                 | Next Step                              |
| ----------------------- | ----: | ------------------------ | -------------------------------------- |
| Least privilege | 3 | [Tool-free model and restricted local workflow](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Implement scoped MCP permissions |
| Zero Trust principles   |     2 | Cybersecurity knowledge  | Apply to agent architecture            |
| Tool allowlisting       |     1 | Security knowledge       | Implement in Agent Security Playground |
| Tool authorization      |     1 | Security knowledge       | Implement authorization layer          |
| Human approval controls | 4 | [Exact revision ID and SHA-256 approval](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Test concurrent review |
| Input validation | 4 | [Strict schemas, source and payload limits](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Expand regression tests |
| Output validation | 4 | [Citation, schema and Markdown checks](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Evaluate semantic accuracy |
| Secrets management | 4 | [Environment variables and server-side credentials](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Add secret scanning |
| Agent identity          |     0 | —                        | Research identity models               |
| Agent authentication    |     0 | —                        | Build authentication experiment        |
| Agent authorization     |     1 | IAM knowledge            | Build scoped permissions               |
| Secure memory           |     0 | —                        | Build memory-security experiment       |
| Security logging | 4 | [Sanitized logs and categorized failures](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Add agent telemetry |
| Agent tracing           |     0 | —                        | Add tracing to project                 |
| Policy enforcement      |     1 | Security background      | Build policy engine experiment         |
| Rate limiting | 3 | [Daily AI budgets and concurrency bounds](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Test distributed rate limits |

---

# AI Red Teaming

| Skill                        | Level | Evidence                    | Next Step                          |
| ---------------------------- | ----: | --------------------------- | ---------------------------------- |
| Adversarial test planning | 3 | [ThreatLens security regression planning; not AI red teaming](https://github.com/millie-altman/threat-lens) | Build model-specific attack fixtures |
| Prompt injection testing     |     1 | Research                    | Build attack library               |
| Jailbreak testing            |     0 | —                           | Controlled testing lab             |
| Tool-abuse testing           |     0 | —                           | Build security tests               |
| Authorization-bypass testing |     1 | Security knowledge          | Test agent controls                |
| Data-leakage testing         |     1 | Security knowledge          | Build AI-specific test             |
| Memory-poisoning testing     |     0 | —                           | Build lab                          |
| RAG-poisoning testing        |     0 | —                           | Build lab                          |
| Goal-hijacking testing       |     0 | —                           | Build lab                          |
| Multi-agent attack testing   |     0 | —                           | Build compromised-agent experiment |
| Automated red teaming        |     0 | —                           | Build Red Team Harness             |
| Security scoring             |     0 | —                           | Define severity model              |
| Remediation reporting        |     2 | Cybersecurity documentation | Apply to AI findings               |

---

# Threat Modeling

| Skill                         | Level | Evidence                 | Next Step                             |
| ----------------------------- | ----: | ------------------------ | ------------------------------------- |
| Asset identification | 4 | [Protected asset inventory](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Extend to MCP implementation |
| Trust-boundary identification | 4 | [Documented network, storage and AI boundaries](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Extend to MCP implementation |
| Data-flow analysis | 4 | [System architecture and data-flow diagrams](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Extend to MCP implementation |
| Threat-actor identification | 4 | [Documented adversary scenarios](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Extend to MCP implementation |
| Attack-surface mapping | 4 | [Application and model attack surfaces](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Extend to MCP implementation |
| Risk assessment | 4 | [STRIDE and likelihood-impact assessment](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Extend to MCP implementation |
| Control selection | 4 | [Threat-to-control traceability](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Extend to MCP implementation |
| Residual risk | 4 | [Documented residual risks](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Extend to MCP implementation |
| AI-specific threat modeling | 4 | [Research and editorial model trust boundaries](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md) | Extend to MCP implementation |

---

# Multi-Agent Security

| Skill                        | Level | Evidence | Next Step                    |
| ---------------------------- | ----: | -------- | ---------------------------- |
| Agent-to-agent trust         |     0 | —        | Research                     |
| Agent identity               |     0 | —        | Build identity model         |
| Delegation security          |     0 | —        | Create delegation lab        |
| Privilege inheritance        |     0 | —        | Build permissions experiment |
| Compromised-agent scenarios  |     0 | —        | Build controlled attack      |
| Shared-memory risk           |     0 | —        | Build multi-agent memory lab |
| Cross-agent prompt injection |     0 | —        | Create adversarial scenario  |
| Orchestrator security        |     0 | —        | Threat-model orchestrator    |
| Multi-agent least privilege  |     0 | —        | Design secure architecture   |

---

# AI Governance

| Skill                    | Level | Evidence                   | Next Step                   |
| ------------------------ | ----: | -------------------------- | --------------------------- |
| AI system inventory      |     0 | —                          | Build sample inventory      |
| AI risk assessment | 4 | [Documented AI threats and residual risks](https://github.com/millie-altman/threat-lens) | Assess MCP implementation |
| AI risk register         |     1 | Risk background            | Build project register      |
| AI control mapping       |     0 | —                          | Map controls to framework   |
| Human oversight planning | 4 | [Revision-bound human approval](https://github.com/millie-altman/threat-lens) | Evaluate reviewer controls |
| AI incident response     |     1 | IR knowledge               | Adapt IR plan for AI        |
| AI acceptable-use policy |     0 | —                          | Draft policy                |
| AI vendor risk           |     1 | Third-party risk awareness | Build vendor assessment     |
| Evidence management | 4 | [Verified snapshots, provenance and CI evidence](https://github.com/millie-altman/threat-lens) | Package release evidence |
| AI system documentation | 4 | [Architecture, threat model and development log](https://github.com/millie-altman/threat-lens) | Maintain documentation |
| AI governance lifecycle  |     0 | —                          | Complete governance project |

---

# Frameworks and Standards

| Framework / Standard         | Level | Evidence                 | Next Step                        |
| ---------------------------- | ----: | ------------------------ | -------------------------------- |
| NIST AI RMF                  |     0 | —                        | Study framework                  |
| NIST Cybersecurity Framework |     2 | Cybersecurity background | Apply to AI system               |
| OWASP GenAI / LLM guidance   |     0 | —                        | Study current guidance           |
| MITRE ATLAS                  |     0 | —                        | Study attack techniques          |
| ISO/IEC 42001                |     0 | —                        | Study AI management system       |
| NIST SP 800-series           |     2 | Cybersecurity studies    | Apply where relevant             |
| MITRE ATT&CK                 |     3 | Cybersecurity experience | Integrate with SOC project       |
| EU AI regulatory concepts    |     0 | —                        | Research applicable requirements |

---

# Security Operations & Threat Intelligence

| Skill                        | Level | Evidence                    | Next Step                   |
| ---------------------------- | ----: | --------------------------- | --------------------------- |
| Alert triage                 |     3 | Cybersecurity labs/projects | Integrate with SOC agent    |
| IOC extraction               |     3 | CTI experience              | Automate with agent         |
| IOC enrichment               |     3 | CTI projects                | Integrate with AI workflow  |
| Threat-intelligence analysis | 4 | [CVE research, provenance and cited drafts](https://github.com/millie-altman/threat-lens) | Evaluate factual accuracy |
| MITRE ATT&CK mapping         |     3 | Cybersecurity experience    | Automate carefully          |
| Log analysis                 |     3 | Security labs               | Build log-analysis agent    |
| Incident reporting           |     3 | Cybersecurity projects      | Generate AI-assisted report |
| Human analyst escalation     |     2 | IR knowledge                | Build HITL workflow         |
| Automated containment        |     1 | Security knowledge          | Keep human-authorized       |

---

# IAM & Access Control

| Skill                 | Level | Evidence               | Next Step                      |
| --------------------- | ----: | ---------------------- | ------------------------------ |
| Authentication        |     2 | IT/security background | Apply to agent tools           |
| Authorization         |     2 | IT/security background | Build scoped agent permissions |
| RBAC                  |     2 | IAM knowledge          | Apply to agents                |
| Least privilege       |     2 | Security knowledge     | Build project control          |
| Service identities    |     1 | IAM knowledge          | Research agent identities      |
| Privileged actions    |     2 | Security knowledge     | Add human approval             |
| Access logging        |     2 | Security knowledge     | Apply to agent actions         |
| Secret/token handling |     2 | Security fundamentals  | Apply securely                 |

---

# Python & Development

| Skill                 | Level | Evidence                   | Next Step                        |
| --------------------- | ----: | -------------------------- | -------------------------------- |
| Python fundamentals | 4 | [Modular Python pipeline](https://github.com/millie-altman/threat-lens) | Maintain and extend implementation |
| Functions | 4 | [Reusable processing and validation functions](https://github.com/millie-altman/threat-lens) | Maintain and extend implementation |
| Modules/packages | 4 | [Collectors, schemas, storage and API modules](https://github.com/millie-altman/threat-lens) | Maintain and extend implementation |
| API interaction | 4 | [HTTPX collectors and OpenAI Responses API](https://github.com/millie-altman/threat-lens) | Maintain and extend implementation |
| JSON handling | 4 | [Strict parsing and validated snapshots](https://github.com/millie-altman/threat-lens) | Maintain and extend implementation |
| Environment variables | 4 | [Optional server-side API credentials](https://github.com/millie-altman/threat-lens) | Maintain and extend implementation |
| Exception handling | 4 | [Sanitized failures and controlled exit codes](https://github.com/millie-altman/threat-lens) | Maintain and extend implementation |
| Logging | 4 | [Sanitized operational logs](https://github.com/millie-altman/threat-lens) | Maintain and extend implementation |
| Testing | 4 | [Historical 351-test hosted regression baseline](https://github.com/millie-altman/threat-lens) | Maintain and extend implementation |
| Async programming     |     0 | —                          | Learn as agent workflows require |
| Type hints | 4 | [Typed schemas and data contracts](https://github.com/millie-altman/threat-lens) | Maintain and extend implementation |
| Dependency management | 4 | [Hash-pinned dependencies and clean builds](https://github.com/millie-altman/threat-lens) | Maintain and extend implementation |

---

# Git & GitHub

| Skill                  | Level | Evidence           | Next Step                     |
| ---------------------- | ----: | ------------------ | ----------------------------- |
| Repository creation    |     3 | Existing projects  | Continue                      |
| README documentation   |     4 | Existing portfolio | Maintain quality              |
| GitHub web editing     |     3 | Current workflow   | Continue                      |
| Project organization   |     3 | Current portfolio  | Standardize templates         |
| Issues                 |     1 | Limited use        | Use for project backlog       |
| Branches | 3 | [ThreatLens feature branch workflow](https://github.com/millie-altman/threat-lens) | Standardize branch practices |
| Pull requests | 3 | [ThreatLens pull request workflow](https://github.com/millie-altman/threat-lens) | Document review criteria |
| Releases               |     0 | —                  | Publish completed projects    |
| GitHub Actions | 4 | [Automated security and quality gates](https://github.com/millie-altman/threat-lens/blob/main/.github/workflows/threatlens-ci.yml) | Add release verification |
| Security documentation | 4 | [Threat model and SECURITY.md](https://github.com/millie-altman/threat-lens) | Document MCP controls |

---

# AI Security Observability

| Skill                          | Level | Evidence                 | Next Step                  |
| ------------------------------ | ----: | ------------------------ | -------------------------- |
| Agent execution logging        |     0 | —                        | Add to first project       |
| Tool-call logging              |     0 | —                        | Build structured logging   |
| Authorization-decision logging |     0 | —                        | Add policy logs            |
| Security event classification  |     2 | Cybersecurity background | Adapt to agents            |
| Agent tracing                  |     0 | —                        | Add tracing                |
| Anomaly detection              |     1 | Security background      | Apply to agent behavior    |
| Security dashboards | 4 | [ThreatLens CTI workbench and evidence views](https://github.com/millie-altman/threat-lens) | Add AI telemetry dashboard |
| AI incident telemetry          |     0 | —                        | Define event schema        |

---

# Compliance & Evidence

| Skill                         | Level | Evidence                      | Next Step                      |
| ----------------------------- | ----: | ----------------------------- | ------------------------------ |
| Control documentation | 4 | [Threat-to-control traceability](https://github.com/millie-altman/threat-lens) | Map controls to AI frameworks |
| Policy writing                |     2 | Professional documentation    | Draft AI policy                |
| SOP development               |     3 | Professional experience       | Apply to AI governance         |
| Evidence collection | 4 | [Verified snapshots and CI reports](https://github.com/millie-altman/threat-lens) | Package release evidence |
| Risk documentation | 4 | [STRIDE residual-risk documentation](https://github.com/millie-altman/threat-lens) | Review before release |
| Audit readiness | 3 | [Independent CI evidence validation; not an external audit](https://github.com/millie-altman/threat-lens) | Create release evidence package |
| Framework crosswalks          |     0 | —                             | Build framework mapping        |
| Control effectiveness testing | 4 | [Adversarial regression and hosted failure tests](https://github.com/millie-altman/threat-lens) | Add MCP security tests |

---

# Portfolio Evidence Tracker

| Portfolio Item | Engineering | Security | Red Team | Governance | Status |
| --- | --- | --- | --- | --- | --- |
| [ThreatLens](https://github.com/millie-altman/threat-lens) | Implemented | Implemented | Security regression only | Documented controls and risks | Local MVP / release preparation |
| [Course Labs](../course-labs/) | Learning exercises | Varies | — | — | In progress |
| [Agent Security Playground](../projects/agent-security-playground/README.md) | Planned | Planned | Planned | Planned | Design only |
| [Secure MCP Server](../projects/secure-mcp-server/README.md) | Planned | Planned | Planned | Planned | Design only |
| [Agentic SOC Analyst](../projects/agentic-soc-analyst/README.md) | Planned | Planned | Planned | Planned | Design only |
| Multi-Agent Security Lab | Planned | Planned | Planned | — | Planned |
| AI Red Team Harness | Planned | Planned | Planned | — | Planned |
| [AI Governance Assessment](../governance/) | — | Sample controls | — | Educational exercises | In progress |
| Agent Security Gateway | Planned | Planned | Planned | Planned | Future |
| Capstone | Planned | Planned | Planned | Planned | Future |

---

# Current Strengths

Current strengths that transfer well into Agentic AI Security include:

* Cybersecurity fundamentals
* Threat intelligence
* Security operations
* Incident-response concepts
* MITRE ATT&CK
* Risk identification
* STRIDE threat modeling and residual-risk documentation
* IAM and least-privilege principles
* Security documentation
* Python engineering, API integration and structured data validation
* Automated security testing, CI evidence gates and dependency governance
* Human-in-the-loop AI research and cited reporting
* Technical research
* Communicating technical findings

---

# Current Development Priorities

## Highest Priority

* Implement Secure MCP Server authentication, scoped tool permissions and audit logging.
* Build a bounded tool-calling agent and controlled prompt-injection test fixtures.
* Evaluate AI-generated claims against source evidence and measure model-output quality.
* Maintain ThreatLens security regression evidence and prepare the local MVP release.

## Medium Priority

* Multi-agent systems
* Agent identity
* AI red teaming
* Agent evaluation
* AI governance
* AI security logging

## Later

* Secure deployment
* AI observability
* Automated security evaluation
* Advanced policy enforcement
* Enterprise governance architecture

---

# Monthly Review

At least once per month:

1. Review each skill area.
2. Increase levels only when justified.
3. Add links to portfolio evidence.
4. Identify skills with high study but low practical evidence.
5. Select one or two skills to prioritize next.
6. Update the roadmap when career interests change.

---

# Evidence Rule

A skill should not be marked as **Portfolio Demonstrated (Level 4)** simply because I completed a course covering the topic.

Level 4 requires independent evidence such as:

* Original code
* Security testing
* Threat models
* Architecture documentation
* Research
* Analysis
* Control implementation
* Governance documentation
* Test results
* Demonstrated project outcomes

The goal is not to maximize the numbers.

The goal is for the matrix to accurately reflect what I can demonstrate.


---

# Skill Levels

Use the following scale:

| Level | Meaning                           |
| ----- | --------------------------------- |
| 0     | Not Started                       |
| 1     | Awareness                         |
| 2     | Guided Practice                   |
| 3     | Independent Practice              |
| 4     | Portfolio Demonstrated            |
| 5     | Advanced / Repeated Demonstration |

A skill should only reach **Level 4** when there is clear portfolio evidence inside this repository.

---

# Agentic AI Engineering

| Skill                       | Level | Evidence   | Next Step                          |
| --------------------------- | ----: | ---------- | ---------------------------------- |
| Agent architecture          |     1 | Coursework | Complete architecture-focused lab  |
| Agent loops                 |     1 | Coursework | Build simple agent loop            |
| Tool calling                |     1 | Coursework | Complete tool-calling lab          |
| Structured outputs          |     1 | Coursework | Build structured response workflow |
| Agent orchestration         |     0 | —          | Complete orchestration lab         |
| Multi-agent systems         |     0 | —          | Build multi-agent experiment       |
| Agent memory                |     0 | —          | Complete memory lab                |
| Retrieval                   |     0 | —          | Build retrieval-enabled agent      |
| RAG architecture            |     0 | —          | Build controlled RAG example       |
| Human-in-the-loop workflows |     0 | —          | Add approval control to project    |
| Agent evaluation            |     0 | —          | Define success/failure criteria    |
| Agent deployment            |     0 | —          | Deploy controlled application      |
| Model selection             |     1 | Coursework | Compare model behavior             |
| Prompt design               |     1 | Coursework | Document prompt design decisions   |

---

# Model Context Protocol

| Skill                   | Level | Evidence | Next Step                          |
| ----------------------- | ----: | -------- | ---------------------------------- |
| MCP concepts            |     0 | —        | Complete MCP coursework            |
| MCP clients             |     0 | —        | Build MCP client                   |
| MCP servers             |     0 | —        | Build basic MCP server             |
| Tool discovery          |     0 | —        | Document discovery workflow        |
| MCP permissions         |     0 | —        | Build authorization experiment     |
| MCP authentication      |     0 | —        | Add authentication                 |
| MCP threat modeling     |     0 | —        | Create formal threat model         |
| Malicious MCP testing   |     0 | —        | Build controlled adversarial lab   |
| Secure MCP architecture |     0 | —        | Complete Secure MCP Server project |

---

# AI Security Fundamentals

| Skill                            | Level | Evidence                            | Next Step                          |
| -------------------------------- | ----: | ----------------------------------- | ---------------------------------- |
| AI attack surface identification |     1 | Cybersecurity background + research | Apply to first agent lab           |
| Direct prompt injection          |     1 | Research                            | Perform controlled attack          |
| Indirect prompt injection        |     0 | —                                   | Build indirect injection lab       |
| System prompt extraction         |     0 | —                                   | Test controlled agent              |
| Sensitive data leakage           |     1 | Security background                 | Demonstrate AI-specific example    |
| Excessive agency                 |     1 | Research                            | Build over-permissioned agent      |
| Unauthorized tool use            |     1 | Security background                 | Build tool-abuse test              |
| Insecure output handling         |     0 | —                                   | Create output-validation lab       |
| Memory poisoning                 |     0 | —                                   | Build memory experiment            |
| RAG poisoning                    |     0 | —                                   | Build poisoned-document lab        |
| Tool-output manipulation         |     0 | —                                   | Build malicious tool-response lab  |
| Agent goal manipulation          |     0 | —                                   | Build adversarial test             |
| Secrets exposure                 |     1 | Security background                 | Demonstrate secure secret handling |
| Secure failure modes             |     1 | Security fundamentals               | Implement fail-safe behavior       |

---

# Secure Agent Engineering

| Skill                   | Level | Evidence                 | Next Step                              |
| ----------------------- | ----: | ------------------------ | -------------------------------------- |
| Least privilege         |     2 | Cybersecurity experience | Apply to agent tools                   |
| Zero Trust principles   |     2 | Cybersecurity knowledge  | Apply to agent architecture            |
| Tool allowlisting       |     1 | Security knowledge       | Implement in Agent Security Playground |
| Tool authorization      |     1 | Security knowledge       | Implement authorization layer          |
| Human approval controls |     1 | Research                 | Build approval workflow                |
| Input validation        |     2 | Security fundamentals    | Apply to agent inputs                  |
| Output validation       |     1 | Research                 | Implement output checks                |
| Secrets management      |     2 | Security fundamentals    | Apply to AI project                    |
| Agent identity          |     0 | —                        | Research identity models               |
| Agent authentication    |     0 | —                        | Build authentication experiment        |
| Agent authorization     |     1 | IAM knowledge            | Build scoped permissions               |
| Secure memory           |     0 | —                        | Build memory-security experiment       |
| Security logging        |     2 | Cybersecurity background | Add structured agent logging           |
| Agent tracing           |     0 | —                        | Add tracing to project                 |
| Policy enforcement      |     1 | Security background      | Build policy engine experiment         |
| Rate limiting           |     1 | Security fundamentals    | Add rate limits to project             |

---

# AI Red Teaming

| Skill                        | Level | Evidence                    | Next Step                          |
| ---------------------------- | ----: | --------------------------- | ---------------------------------- |
| Adversarial test planning    |     2 | Cybersecurity background    | Apply to first agent               |
| Prompt injection testing     |     1 | Research                    | Build attack library               |
| Jailbreak testing            |     0 | —                           | Controlled testing lab             |
| Tool-abuse testing           |     0 | —                           | Build security tests               |
| Authorization-bypass testing |     1 | Security knowledge          | Test agent controls                |
| Data-leakage testing         |     1 | Security knowledge          | Build AI-specific test             |
| Memory-poisoning testing     |     0 | —                           | Build lab                          |
| RAG-poisoning testing        |     0 | —                           | Build lab                          |
| Goal-hijacking testing       |     0 | —                           | Build lab                          |
| Multi-agent attack testing   |     0 | —                           | Build compromised-agent experiment |
| Automated red teaming        |     0 | —                           | Build Red Team Harness             |
| Security scoring             |     0 | —                           | Define severity model              |
| Remediation reporting        |     2 | Cybersecurity documentation | Apply to AI findings               |

---

# Threat Modeling

| Skill                         | Level | Evidence                 | Next Step                             |
| ----------------------------- | ----: | ------------------------ | ------------------------------------- |
| Asset identification          |     3 | Cybersecurity background | Apply to AI systems                   |
| Trust-boundary identification |     2 | Security background      | Apply to first agent                  |
| Data-flow analysis            |     2 | Security background      | Document agent flows                  |
| Threat-actor identification   |     3 | Cybersecurity background | Add AI-specific actors                |
| Attack-surface mapping        |     3 | Cybersecurity background | Apply to agent architecture           |
| Risk assessment               |     2 | Security background      | Build AI risk register                |
| Control selection             |     2 | Security background      | Apply to AI projects                  |
| Residual risk                 |     1 | Risk knowledge           | Document in threat model              |
| AI-specific threat modeling   |     0 | —                        | Complete first formal AI threat model |

---

# Multi-Agent Security

| Skill                        | Level | Evidence | Next Step                    |
| ---------------------------- | ----: | -------- | ---------------------------- |
| Agent-to-agent trust         |     0 | —        | Research                     |
| Agent identity               |     0 | —        | Build identity model         |
| Delegation security          |     0 | —        | Create delegation lab        |
| Privilege inheritance        |     0 | —        | Build permissions experiment |
| Compromised-agent scenarios  |     0 | —        | Build controlled attack      |
| Shared-memory risk           |     0 | —        | Build multi-agent memory lab |
| Cross-agent prompt injection |     0 | —        | Create adversarial scenario  |
| Orchestrator security        |     0 | —        | Threat-model orchestrator    |
| Multi-agent least privilege  |     0 | —        | Design secure architecture   |

---

# AI Governance

| Skill                    | Level | Evidence                   | Next Step                   |
| ------------------------ | ----: | -------------------------- | --------------------------- |
| AI system inventory      |     0 | —                          | Build sample inventory      |
| AI risk assessment       |     1 | Risk background            | Assess first agent          |
| AI risk register         |     1 | Risk background            | Build project register      |
| AI control mapping       |     0 | —                          | Map controls to framework   |
| Human oversight planning |     1 | Security knowledge         | Document approval controls  |
| AI incident response     |     1 | IR knowledge               | Adapt IR plan for AI        |
| AI acceptable-use policy |     0 | —                          | Draft policy                |
| AI vendor risk           |     1 | Third-party risk awareness | Build vendor assessment     |
| Evidence management      |     1 | Compliance concepts        | Store project evidence      |
| AI system documentation  |     2 | Documentation experience   | Apply consistently          |
| AI governance lifecycle  |     0 | —                          | Complete governance project |

---

# Frameworks and Standards

| Framework / Standard         | Level | Evidence                 | Next Step                        |
| ---------------------------- | ----: | ------------------------ | -------------------------------- |
| NIST AI RMF                  |     0 | —                        | Study framework                  |
| NIST Cybersecurity Framework |     2 | Cybersecurity background | Apply to AI system               |
| OWASP GenAI / LLM guidance   |     0 | —                        | Study current guidance           |
| MITRE ATLAS                  |     0 | —                        | Study attack techniques          |
| ISO/IEC 42001                |     0 | —                        | Study AI management system       |
| NIST SP 800-series           |     2 | Cybersecurity studies    | Apply where relevant             |
| MITRE ATT&CK                 |     3 | Cybersecurity experience | Integrate with SOC project       |
| EU AI regulatory concepts    |     0 | —                        | Research applicable requirements |

---

# Security Operations & Threat Intelligence

| Skill                        | Level | Evidence                    | Next Step                   |
| ---------------------------- | ----: | --------------------------- | --------------------------- |
| Alert triage                 |     3 | Cybersecurity labs/projects | Integrate with SOC agent    |
| IOC extraction               |     3 | CTI experience              | Automate with agent         |
| IOC enrichment               |     3 | CTI projects                | Integrate with AI workflow  |
| Threat-intelligence analysis |     3 | CTI portfolio               | Build threat-intel agent    |
| MITRE ATT&CK mapping         |     3 | Cybersecurity experience    | Automate carefully          |
| Log analysis                 |     3 | Security labs               | Build log-analysis agent    |
| Incident reporting           |     3 | Cybersecurity projects      | Generate AI-assisted report |
| Human analyst escalation     |     2 | IR knowledge                | Build HITL workflow         |
| Automated containment        |     1 | Security knowledge          | Keep human-authorized       |

---

# IAM & Access Control

| Skill                 | Level | Evidence               | Next Step                      |
| --------------------- | ----: | ---------------------- | ------------------------------ |
| Authentication        |     2 | IT/security background | Apply to agent tools           |
| Authorization         |     2 | IT/security background | Build scoped agent permissions |
| RBAC                  |     2 | IAM knowledge          | Apply to agents                |
| Least privilege       |     2 | Security knowledge     | Build project control          |
| Service identities    |     1 | IAM knowledge          | Research agent identities      |
| Privileged actions    |     2 | Security knowledge     | Add human approval             |
| Access logging        |     2 | Security knowledge     | Apply to agent actions         |
| Secret/token handling |     2 | Security fundamentals  | Apply securely                 |

---

# Python & Development

| Skill                 | Level | Evidence                   | Next Step                        |
| --------------------- | ----: | -------------------------- | -------------------------------- |
| Python fundamentals   |     3 | Existing security projects | Continue practice                |
| Functions             |     3 | Existing projects          | Apply to agents                  |
| Modules/packages      |     2 | Existing projects          | Improve project structure        |
| API interaction       |     2 | Existing projects          | Use AI/model APIs                |
| JSON handling         |     2 | Security projects          | Use structured outputs           |
| Environment variables |     2 | Existing projects          | Use for secrets                  |
| Exception handling    |     2 | Existing projects          | Add secure error handling        |
| Logging               |     2 | Security projects          | Implement structured logs        |
| Testing               |     1 | Limited portfolio evidence | Add pytest/security tests        |
| Async programming     |     0 | —                          | Learn as agent workflows require |
| Type hints            |     1 | Basic familiarity          | Use consistently                 |
| Dependency management |     1 | Basic familiarity          | Improve project hygiene          |

---

# Git & GitHub

| Skill                  | Level | Evidence           | Next Step                     |
| ---------------------- | ----: | ------------------ | ----------------------------- |
| Repository creation    |     3 | Existing projects  | Continue                      |
| README documentation   |     4 | Existing portfolio | Maintain quality              |
| GitHub web editing     |     3 | Current workflow   | Continue                      |
| Project organization   |     3 | Current portfolio  | Standardize templates         |
| Issues                 |     1 | Limited use        | Use for project backlog       |
| Branches               |     1 | Basic knowledge    | Practice with larger projects |
| Pull requests          |     1 | Basic knowledge    | Use for controlled changes    |
| Releases               |     0 | —                  | Publish completed projects    |
| GitHub Actions         |     0 | —                  | Add automated testing later   |
| Security documentation |     2 | Current templates  | Build SECURITY.md             |

---

# AI Security Observability

| Skill                          | Level | Evidence                 | Next Step                  |
| ------------------------------ | ----: | ------------------------ | -------------------------- |
| Agent execution logging        |     0 | —                        | Add to first project       |
| Tool-call logging              |     0 | —                        | Build structured logging   |
| Authorization-decision logging |     0 | —                        | Add policy logs            |
| Security event classification  |     2 | Cybersecurity background | Adapt to agents            |
| Agent tracing                  |     0 | —                        | Add tracing                |
| Anomaly detection              |     1 | Security background      | Apply to agent behavior    |
| Security dashboards            |     1 | Security concepts        | Build governance dashboard |
| AI incident telemetry          |     0 | —                        | Define event schema        |

---

# Compliance & Evidence

| Skill                         | Level | Evidence                      | Next Step                      |
| ----------------------------- | ----: | ----------------------------- | ------------------------------ |
| Control documentation         |     2 | Security background           | Apply to AI projects           |
| Policy writing                |     2 | Professional documentation    | Draft AI policy                |
| SOP development               |     3 | Professional experience       | Apply to AI governance         |
| Evidence collection           |     2 | Security/compliance knowledge | Build evidence folder          |
| Risk documentation            |     2 | Security knowledge            | Build AI risk register         |
| Audit readiness               |     1 | Compliance knowledge          | Create sample evidence package |
| Framework crosswalks          |     0 | —                             | Build framework mapping        |
| Control effectiveness testing |     1 | Security background           | Apply to AI controls           |

---

# Portfolio Evidence Tracker

This section tracks which major skills have visible proof in GitHub.

| Portfolio Item            | Engineering | Security | Red Team | Governance | Status      |
| ------------------------- | ----------- | -------- | -------- | ---------- | ----------- |
| Course Labs               | ✅           | 🟡       | —        | —          | In Progress |
| Agent Security Playground | ✅           | ✅        | ✅        | 🟡         | Planned     |
| Secure MCP Server         | ✅           | ✅        | ✅        | 🟡         | Planned     |
| Multi-Agent Security Lab  | ✅           | ✅        | ✅        | —          | Planned     |
| AI Red Team Harness       | ✅           | ✅        | ✅        | —          | Planned     |
| Agentic SOC Analyst       | ✅           | ✅        | 🟡       | 🟡         | Planned     |
| AI Governance Assessment  | 🟡          | ✅        | —        | ✅          | Planned     |
| Agent Security Gateway    | ✅           | ✅        | ✅        | 🟡         | Future      |
| Capstone                  | ✅           | ✅        | ✅        | ✅          | Future      |

---

# Current Strengths

Current strengths that transfer well into Agentic AI Security include:

* Cybersecurity fundamentals
* Threat intelligence
* Security operations
* Incident-response concepts
* MITRE ATT&CK
* Risk identification
* Threat modeling concepts
* IAM and least-privilege principles
* Security documentation
* Python fundamentals
* Technical research
* Communicating technical findings

---

# Current Development Priorities

## Highest Priority

* Agent architecture
* Tool calling
* Agent permissions
* Agent security boundaries
* Prompt injection
* Human-in-the-loop security
* MCP
* AI-specific threat modeling

## Medium Priority

* Multi-agent systems
* Agent identity
* AI red teaming
* Agent evaluation
* AI governance
* AI security logging

## Later

* Secure deployment
* AI observability
* Automated security evaluation
* Advanced policy enforcement
* Enterprise governance architecture

---

# Monthly Review

At least once per month:

1. Review each skill area.
2. Increase levels only when justified.
3. Add links to portfolio evidence.
4. Identify skills with high study but low practical evidence.
5. Select one or two skills to prioritize next.
6. Update the roadmap when career interests change.

---

# Evidence Rule

A skill should not be marked as **Portfolio Demonstrated (Level 4)** simply because I completed a course covering the topic.

Level 4 requires independent evidence such as:

* Original code
* Security testing
* Threat models
* Architecture documentation
* Research
* Analysis
* Control implementation
* Governance documentation
* Test results
* Demonstrated project outcomes

The goal is not to maximize the numbers.

The goal is for the matrix to accurately reflect what I can demonstrate.
