# ThreatLens

*Security-first cyber threat intelligence platform designed for agentic AI integration.*

**Version target:** v0.1.0 — Secure Intelligence Collection Foundation  
**Status:** Release preparation | Phase 1  
**Project:** Agentic AI Security Lab · Cyber Grad Chronicles

ThreatLens is designed to automate the collection, verification, analysis, and reporting of cyber threat intelligence. The initial implementation establishes a deterministic, security-tested collection pipeline before introducing LLMs, autonomous agents, or automated publishing. AI execution is disabled in v0.1.0.

## Original project proposal

The long-term vision is an agentic AI-powered cyber threat intelligence platform serving three objectives:

1. **Personal research assistant:** automate repetitive intelligence collection and analysis.
2. **Public educational resource:** translate complex cybersecurity incidents into understandable intelligence briefs.
3. **Professional portfolio:** demonstrate agentic AI engineering, cybersecurity, automation, and secure system design.

### Proposed capabilities

| Capability | Intended outcome | Current status |
|---|---|---|
| Intelligence collection | Collect vulnerabilities, advisories, news, vendor research and threat actor activity | CISA KEV implemented; other sources planned |
| Source verification | Cross-reference claims, identify conflicts and distinguish speculation from confirmed facts | Source authorization and structural validation implemented; cross-source verification planned |
| Intelligence analysis | Extract CVEs, IOCs, affected organizations, threat actors, attack vectors and MITRE ATT&CK techniques | Structured CISA CVE normalization implemented; AI extraction planned |
| Risk and impact assessment | Assess effects on individuals, businesses, governments and critical infrastructure | Planned |
| Report generation | Technical reports, executive briefs, public explanations and CGC research articles | Collection summary implemented; intelligence products planned |
| Human review | Require verification and approval before publication or external distribution | Policy and review fields defined; approval workflow planned |

## What has been accomplished

- Modular Python project, centralized YAML configuration and validated Pydantic data contracts.
- Secure CISA KEV collection with HTTPS, exact hostname allowlisting, TLS verification, bounded retries and response sizes, and strict JSON validation.
- Deterministic UUID5 record identities, source provenance, UTC timestamps and deduplication with deterministic tie handling.
- Local JSON snapshots with unique filenames, atomic individual writes, SHA-256 sidecars, bounded reads, path restrictions and schema revalidation.
- Independent application integrity checks for normalization, deduplication and persistence round trips; categorized exit codes and sanitized operational logging.
- STRIDE threat modeling, adversarial regression tests, dependency governance and documented residual risks.
- Hash-pinned bootstrap, runtime and development dependencies; clean-environment rebuilds and vulnerability assessments.
- GitHub Actions security gates, independent evidence validation and a controlled hosted failure test.

### Verification baseline

| Metric | Result |
|---|---:|
| Application tests | 231 (65 functional, 166 security-focused) |
| CI evidence validator tests | 120 |
| Total regression tests | 351 passed; 0 failed or skipped |
| Application combined statement/branch coverage | 99.30% (705/710) |
| CI module combined coverage | 98.67% (222/225) |
| Minimum combined coverage per scope | 98% |
| Bandit findings | 0 across 1,672 lines |
| Known dependency vulnerabilities reported | 0 across five hosted assessments |
| Required CI evidence reports | 9/9 in positive assessment |
| Controlled incomplete-evidence test | Rejected, exit code 1 |
| Historical live CISA KEV collection | 1,805 records, verified; 2.45 s on Nov 25, 2026 |

Hosted assessment baseline: November 28, 2026. Historical live results are not current catalog counts or performance guarantees. Coverage and security scans do not prove absence of vulnerabilities.

## Current architecture

```mermaid
flowchart LR
    C[CISA KEV] -->|HTTPS| A[Secure collector]
    A --> V[Schema validation]
    V --> N[Normalize and verify]
    N --> D[Deduplicate and verify]
    D --> S[JSON snapshots and SHA-256]
    S --> R[Reload and verify]
    R --> O[Collection summary]
```

`main.py` orchestrates the pipeline. Configuration authorizes sources and sets resource limits. The application treats external content as data, not instructions. See [architecture](docs/architecture.md) for the full system and CI design.

## Proposed agentic architecture

```mermaid
flowchart TD
    S[Authorized intelligence sources] --> C[Collection agent / secure pipeline]
    C --> O[Orchestrator: tasks, state, permissions]
    O --> V[Verification agent]
    O --> A[Analysis agent]
    O --> E[Enrichment agent]
    O --> R[Risk agent]
    V --> Q[Evidence and quality validation]
    A --> Q
    E --> Q
    R --> Q
    Q --> P[Reporting agent]
    P --> H[Human review and approval]
    H --> T[Technical CTI report]
    H --> B[Executive brief]
    H --> U[Public cyber advisory]
    H --> G[CGC research article]
```

This is a target architecture, not an operational agent workflow. Citation checks, injection defenses, confidence assessment, tool permissions and publication approval must be implemented and evaluated before enabling agents.

## Intelligence sources

| Source | Intelligence type | Status |
|---|---|---|
| [CISA KEV](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) | Known exploited vulnerabilities | Enabled |
| [NIST NVD](https://nvd.nist.gov) | CVEs and vulnerability metadata | Configured, disabled |
| CISA cybersecurity advisories | Advisories and RSS | Configured, disabled |
| [MITRE ATT&CK](https://attack.mitre.org) | Adversary tactics and techniques | Proposed |
| [FIRST EPSS](https://www.first.org/epss/) | Exploitation probability | Proposed |
| [AlienVault OTX](https://otx.alienvault.com) | Community intelligence | Proposed |
| [Microsoft Security Blog](https://www.microsoft.com/en-us/security/blog/) | Threat research and advisories | Proposed |
| [Google Threat Intelligence](https://cloud.google.com/blog/topics/threat-intelligence) | Threat actors and campaigns | Proposed |
| [BleepingComputer](https://www.bleepingcomputer.com) | Cybersecurity news | Proposed |
| [The Hacker News](https://thehackernews.com) | Emerging events | Proposed |
| [Cisco Talos](https://blog.talosintelligence.com) | Technical threat research | Proposed |

Source reputation does not establish the truth of individual claims. Proposed sources require authorization and validation before integration.

## Technology stack

**Implemented:** Python 3.12.10, HTTPX, Pydantic, PyYAML, JSON, SHA-256, pytest, RESPX, coverage.py/pytest-cov, Bandit, pip-audit, pip-tools, defusedxml, Git and GitHub Actions.

**Planned or optional:** Feedparser-based RSS collection (dependency present, collector not operational), OpenAI API or alternative LLM provider, LangGraph, SQLite, Streamlit, ChromaDB, n8n, Docker and AWS. HTTPX was selected instead of the originally considered Requests client.

## Getting started

The verified environment is Windows with PowerShell and Python 3.12.10. Run from the ThreatLens directory after cloning the repository and checking out the intended revision. No LLM API key is required.

```powershell
git clone https://github.com/millie-altman/agentic-ai-security.git
cd agentic-ai-security
# During release preparation only:
git switch feature/threatlens-mvp
cd projects/threat-lens
py -3.12 -m venv .venv
$python = '.\.venv\Scripts\python.exe'
& $python --version
```

Confirm the interpreter is exactly 3.12.10 before installing. Install the bootstrap lock first, then choose the runtime or development lock in a fresh environment.

```powershell
& $python -m pip install --require-hashes --no-cache-dir --only-binary=:all: -r requirements-bootstrap-lock.txt
& $python -m pip install --require-hashes --no-cache-dir --only-binary=:all: -r requirements-lock.txt
& $python -m pip check
& $python main.py
```

Stop if any command fails. The run requires network access to the authorized CISA endpoint and writable local data directories. Review `config/sources.yaml` and `config/settings.yaml`; `.env.example` is currently empty because no secrets are required. Do not commit credentials or generated snapshots.

Outputs are validated catalog snapshots in `data/raw/`, normalized snapshots in `data/processed/`, SHA-256 sidecars and a terminal summary. Raw snapshots are serialized validated data, not original HTTP bytes.

### Development verification

In a separate fresh Python 3.12.10 environment, install the bootstrap lock as above and use `requirements-dev-lock.txt` instead of the runtime lock.

```powershell
& $python -m pip check
& $python -m compileall -q src scripts tests main.py
& $python -m bandit -r src scripts main.py
& $python -m pytest tests/security/test_ci_evidence.py -v --cov=scripts --cov-branch --cov-report=term-missing --cov-fail-under=98
& $python -m pytest tests/ -v --cov=src --cov=main --cov-branch --cov-report=term-missing --cov-fail-under=98
```

## CI/CD security

The [ThreatLens CI workflow](../../.github/workflows/threatlens-ci.yml) provisions isolated runtime and development environments, verifies Python and pip, installs hash-locked dependencies, checks dependency consistency, runs five vulnerability assessments, compiles Python, executes Bandit and regression tests, and enforces separate 98% combined coverage gates.

`scripts/validate_ci_evidence.py` independently checks nine required reports: five dependency audits, Bandit JSON, JUnit results and two coverage XML files. It checks inventory completeness, reported vulnerabilities, test results, the 231-application-test baseline and coverage. Artifacts are uploaded even on failure (14-day retention). A controlled hosted test replaced the bootstrap assessment with an empty inventory; the validator rejected it and returned exit code 1.

## Security considerations and limitations

| Risk | Current or proposed control |
|---|---|
| SSRF and malicious URLs | Exact host authorization, HTTPS, no redirects; network-level egress controls planned |
| Malformed or poisoned data | Strict parsing, schemas, provenance and integrity checks; cross-source verification planned |
| Duplicate or stale intelligence | Deterministic deduplication and timestamps; freshness policy planned |
| Dependency compromise | Hash locks, pinned CI actions, vulnerability audits; residual supply-chain risk remains |
| Indirect prompt injection and excessive agency | AI disabled; future instruction isolation, restricted tools and approval gates |
| Hallucinations and false attribution | Future evidence-backed claims, citations and uncertainty labels |
| API abuse | Collection resource bounds; future token and agent budgets |
| Sensitive data exposure | Ignored secrets and sanitized errors; future output filtering |

Current limitations include one operational source, no cross-source correlation, no strict end-to-end collection deadline, no network-level egress enforcement, no transactional multi-file persistence, and no authenticated snapshot or CI report provenance. The application assumes a trusted operator and environment. CI is Windows-only and its test baseline counts tests rather than authenticating individual test identities. Policy flags are not all active enforcement mechanisms. No production deployment or AI security evaluation has been completed.

## Development roadmap

### Phase 1 — Intelligence collection and secure foundation
- [x] Repository and local environment
- [x] CISA KEV integration, structured JSON normalization, timestamps and deduplication
- [x] Secure persistence, integrity verification and threat modeling
- [x] Dependency governance and CI/CD security engineering
- [ ] NVD and RSS integration (deferred beyond v0.1.0)
- [ ] Release documentation, final verification, pull request and v0.1.0 release

### Phase 2 — AI analysis
- [ ] Connect LLM API and extend structured schemas for AI outputs
- [ ] Incident summarization, CVE/IOC/threat actor extraction
- [ ] Source citations and uncertainty labels

### Phase 3 — Agentic workflows
- [ ] LangGraph orchestration and specialized agents
- [ ] Workflow state, persistence and human-in-the-loop review
- [ ] Agent failure handling and retries

### Phase 4 — AI security engineering
- [x] Foundational system threat model
- [ ] Extend threat model for active AI components
- [ ] Prompt injection defenses, least-privilege agent tools
- [ ] Hallucination and attribution evaluations, audit logging and API budgets

### Phase 5 — Dashboard and reporting
- [ ] Streamlit dashboard, technical briefs and public summaries
- [ ] Markdown/JSON report exports and review queue

### Phase 6 — Portfolio publication
- [x] Foundational functional/security evaluations and architecture diagrams
- [ ] Complete AI evaluations, record demonstration, publish sanitized portfolio and CGC Research Lab write-up

## Documentation

- [System architecture](docs/architecture.md)
- [Threat model](docs/threat-model.md)
- [Dependency management](docs/dependency-management.md)
- [Development log](docs/development-log.md)
- [Technical lab write-up](docs/lab-writeup.md)
- [Repository security policy](../../SECURITY.md)
- [Repository license](../../LICENSE)
