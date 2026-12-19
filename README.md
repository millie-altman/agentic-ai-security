# Agentic AI Security Lab

> 📖 **Write-up on Cyber Grad Chronicles:** [AI Security Research on Cyber Grad Chronicles](https://cybergradchronicles.com/research#ai-security-research)

A security engineering and research portfolio focused on building, threat-modeling, evaluating, and governing agentic AI systems.

**Focus:** Agentic AI security · Cyber threat intelligence · Secure tool use · AI governance · Human oversight

This repository documents both implemented systems and proposed security experiments. **Designs and future work are explicitly identified; an architecture diagram is not evidence that a system has been built or tested.**

## Featured implementation

### [ThreatLens — Cyber Threat Intelligence Workbench](https://github.com/millie-altman/threat-lens)

**Status:** Implemented local workbench; portfolio release preparation.

ThreatLens is a security-first CTI platform with authorized data collection, normalized intelligence, integrity-checked local snapshots, search and comparison, optional operator-initiated AI research and drafting, source citations, human review, and Markdown export. The implementation includes Python services, a local API, a Next.js interface, tests, and CI security evidence.

- [Architecture](https://github.com/millie-altman/threat-lens/blob/main/docs/architecture.md)
- [Threat model](https://github.com/millie-altman/threat-lens/blob/main/docs/threat-model.md)
- [Lab write-up](https://github.com/millie-altman/threat-lens/blob/main/docs/lab-writeup.md)
- [Project README, setup, limitations, and historical test evidence](https://github.com/millie-altman/threat-lens)

Do not interpret historical CI metrics in its documentation as a real-time health or production-security guarantee.

## Project directory

| Project | Status | Engineering emphasis |
| --- | --- | --- |
| [ThreatLens](https://github.com/millie-altman/threat-lens) | **Implemented — release preparation** | CTI ingestion, evidence provenance, API, AI-assisted research, human review |
| [Agent Security Playground](projects/agent-security-playground/) | **Design / planned implementation** | Prompt injection, tool misuse, least privilege, controlled adversarial tests |
| [Secure MCP Server](projects/secure-mcp-server/) | **In progress — AI-assisted prototype, under review** | Tool-level authorization, authentication, input validation, approval, audit |
| [Agentic SOC Analyst](projects/agentic-soc-analyst/) | **Design / planned implementation** | Alert triage, IOC enrichment, analyst evidence review, safe boundaries |

Additional proposed work (including an AI red-team harness and deeper governance assessments) is tracked in [the roadmap](docs/roadmap.md), not presented as shipped software.

## Explore the lab

| Area | What to find |
| --- | --- |
| [Research](research/) | Evidence-led analysis of prompt injection, indirect injection, and autonomous offensive cyber |
| [Course labs](course-labs/) | Learning methodology and a reproducible lab record format |
| [Governance](governance/) | AI risk assessment approach, reference control matrix, and sample assessment |
| [Templates](templates/) | Reusable security engineering, lab, assessment, and research documents |
| [Roadmap](docs/roadmap.md) | Skills progression and intended portfolio milestones |
| [Skills matrix](docs/skills-matrix.md) | Skill tracking, learning objectives, and evidence links |

## Engineering methodology

**Build → Understand → Threat Model → Attack (in an authorized lab) → Secure → Evaluate → Govern**

For each implemented project, the goal is to document:
1. Problem, scope, architecture, data flow, and trust boundaries.
2. Authorized tools and identities, with explicit action permissions.
3. Threats, mitigations, assumptions, and residual risk.
4. Reproducible tests and observed results (separated from proposed tests).
5. Human review requirements, traceability, and limitations.

## Research and publication

[Research notes](research/) distinguish conceptual risks, controlled demonstrations, and documented real-world observations. Public-facing research may also appear at [Cyber Grad Chronicles](https://cybergradchronicles.com/research); published claims should retain accessible primary references, and publication requires human editorial review.

## Local development

Each project is independent. **Start with its own README and dependency instructions**; there is no single root-level application or install command. For ThreatLens setup, commands, configuration, and test instructions, see its [project README](https://github.com/millie-altman/threat-lens). Do not use example agents with production credentials, real customer data, or unauthorized endpoints.

## Status and integrity

This is an actively maintained learning and engineering portfolio, not a certified or independently audited production system. Project status, feature completion, and test results are documented per project. Planned projects contain specifications and test plans only until implementation evidence is added.

## Security and use

See [SECURITY.md](SECURITY.md) for the authorized-testing boundary and responsible disclosure guidance. Never commit secrets or sensitive records. This repository is licensed under [LICENSE](LICENSE).
