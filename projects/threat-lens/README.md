# ThreatLens

*Security-first cyber threat intelligence platform designed for agentic AI integration.*

**Release target:** v0.1.0 local ThreatLens MVP

**Status:** Portfolio release preparation

**Project:** Agentic AI Security Lab · Cyber Grad Chronicles

ThreatLens collects authorized cyber threat intelligence and keeps a verified local history. The workbench supports local search and comparison, on-demand AI research and drafting, human review, and Markdown export with publication recorded by the operator. It runs on a trusted workstation and is intended for defensive research and portfolio demonstration.

## Original project proposal

The long-term vision is an agentic AI-powered cyber threat intelligence platform serving three objectives:

1. **Personal research assistant:** automate repetitive intelligence collection and analysis.
2. **Public educational resource:** translate complex cybersecurity incidents into understandable intelligence briefs.
3. **Professional portfolio:** demonstrate agentic AI engineering, cybersecurity, automation, and secure system design.

### Proposed capabilities

The status column records the original foundation-stage assessment. The roadmap below tracks subsequent implementation.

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

### Historical hosted verification baseline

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
    S[CISA KEV, NVD, approved feeds and FIRST EPSS] --> C[Authorized collectors]
    C --> M[Validate, enrich and merge by source identity]
    P[Previous verified snapshot] --> M
    M --> D[Versioned JSON and SHA-256 sidecars]
    D --> F[Loopback FastAPI and Next.js]
    F --> L[Search, compare and inspect evidence]
    F -->|Explicit research or writing action| A[Budgeted tool-free Responses API]
    A --> R[Validated research and cited draft revisions]
    R --> H[Human approves exact Markdown]
    H --> E[Markdown export and local publication record]
```

`main.py` starts the collection workflow in `src/workflow.py`. Configuration authorizes sources and sets resource limits. The application treats external content as data. See [architecture](docs/architecture.md) for the full system and CI design.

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

This diagram preserves the original autonomous orchestration proposal. The MVP implements citation checks, tool-free model calls and human approval in its operator-driven workflow. Autonomous orchestration, cross-source verification and live model evaluation remain future work.

## Intelligence sources

| Source | Intelligence type | Status |
|---|---|---|
| [CISA KEV](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) | Known exploited vulnerabilities | Enabled |
| [NIST NVD](https://nvd.nist.gov/developers/vulnerabilities) | Recently modified CVEs and available CVSS base metrics | Enabled |
| [CISA cybersecurity advisories](https://www.cisa.gov/cybersecurity-advisories/all.xml) | Advisories | Enabled |
| [MITRE ATT&CK](https://attack.mitre.org) | Adversary tactics and techniques | Proposed |
| [FIRST EPSS](https://www.first.org/epss/api) | 30-day exploitation probability, percentile and scoring date | Enabled as CVE enrichment |
| [AlienVault OTX](https://otx.alienvault.com) | Community intelligence | Proposed |
| [Microsoft Security Blog](https://www.microsoft.com/en-us/security/blog/) | Threat research and advisories | Proposed |
| [Google Threat Intelligence](https://cloud.google.com/blog/topics/threat-intelligence) | Threat actors and campaigns | Proposed |
| [BleepingComputer](https://www.bleepingcomputer.com) | Cybersecurity news | Proposed |
| [The Hacker News](https://thehackernews.com) | Emerging events | Proposed |
| [Cisco Talos](https://blog.talosintelligence.com/rss/) | Security news and research | Enabled |

Source reputation does not establish the truth of individual claims. Proposed sources require authorization and validation before integration.

## Technology stack

**Implemented:** Python 3.12.10, FastAPI, Uvicorn, Next.js, React, HTTPX, Pydantic, PyYAML, JSON, SHA-256, pytest, RESPX, coverage.py/pytest-cov, Bandit, pip-audit, pip-tools, defusedxml, Git and GitHub Actions.

Research uses the OpenAI Responses API through the hash-locked Python SDK. RSS and Atom collection uses feedparser and defusedxml.

## Getting started

Use Windows PowerShell, Python **3.12.10**, and Node.js **22 or later** with npm on your PATH. If multiple Python versions are installed, use the full path to the 3.12.10 interpreter for the version check and virtual environment command. Use a short local checkout path on Windows to avoid path length failures when installing the SDK. For a clone, navigate to `projects/threat-lens` under the repository root.

```powershell
python --version
node --version
python -m venv .venv
$python = '.\.venv\Scripts\python.exe'
& $python --version
& $python -m pip install --require-hashes --no-cache-dir --only-binary=:all: -r docs/requirements-bootstrap-lock.txt
& $python -m pip install --require-hashes --no-cache-dir --only-binary=:all: -r docs/requirements-lock.txt
& $python -m pip check
npm.cmd ci --ignore-scripts
$env:Path = (Resolve-Path '.\.venv\Scripts').Path + ';' + $env:Path
npm.cmd run dev
```

Both Python version checks should report 3.12.10. The PATH change applies only to the current PowerShell session and ensures the npm script starts the project's Python interpreter. Open [ThreatLens](http://127.0.0.1:3000) and check [API health](http://127.0.0.1:8000/health). The empty catalog is expected on first run. Settings and local navigation work without credentials. To collect live public intelligence, select **Update Intelligence** or run `& $python main.py` in a second PowerShell session from the project directory after defining `$python` there. Collection requires network access and writable project data directories. Press Ctrl+C to stop the development server.

### Configuration and environment variables

The dashboard and public collectors require no `.env`. To configure optional keys or a model, copy `.env.example` to `.env` in the ThreatLens directory and edit only the settings you need. Process environment values take precedence over the same variables in `.env`. Keep `.env` out of Git.

| Variable | Purpose |
|---|---|
| `OPENAI_API_KEY` | Server-side OpenAI API credential for explicit research, drafting, historical analysis, and AI revisions. Supply it together with `OPENAI_MODEL` only when you intend to use those operations. |
| `OPENAI_MODEL` | Model available to your OpenAI API project that supports Responses Structured Outputs. The app has no fallback model. |
| `NVD_API_KEY` | Optional key for the NVD API. An empty or absent key uses the public quota. ThreatLens sends the key only to the authorized NVD host. |
| `PORT` | Next.js port for `npm.cmd run dev`, default 3000. Set it in PowerShell before starting if you need a different port. |
| `UVICORN_PORT` | FastAPI port and the port used by the Next.js server to reach it, default 8000. Set it in PowerShell before starting. |

For a demonstration with no AI requests, leave the OpenAI variables unset and keep the AI controls disabled in Settings or set `ai.enabled: false` in `config/settings.yaml`. The provider client caches its configuration after initialization. Restart ThreatLens after changing its credentials or model. FIRST EPSS, CISA KEV, CISA advisories and the approved RSS feeds need no keys. The app has no GitHub or blog publishing credentials.

The CLI saves the validated CISA KEV catalog when available in `data/raw/`, and normalized records in `data/processed/`, with SHA-256 sidecars. Both the CLI and dashboard resolve these directories from the ThreatLens project root. Opening the dashboard reads the newest processed snapshot that passes checksum and schema validation. If a newer snapshot fails verification, the dashboard can still show an older verified snapshot. Opening or refreshing the dashboard does not collect intelligence or call AI.

A source failure is logged and a run with usable records can complete as `PARTIAL`. If KEV is unavailable and no other record source returns data, the previous snapshot stays available. Raw snapshots contain serialized validated data.

### Snapshots & Research Library

Open **Snapshots & Research Library** in the localhost dashboard to browse collection and research history. Search by CVE or topic, source ID, and UTC date. The library checks SHA-256 sidecars and schemas before showing previews or issuing JSON downloads. Corrupt or incomplete entries appear with a failed integrity status.

Collections keep their records and source status in one timestamped snapshot. Older snapshots remain readable. Explicit research saves a separate assessment with the original collection ID, evidence, citations, uncertainties, and reported provider usage. The library searches both collections and saved assessments. It connects research to draft, finished, and published articles through the research ID. **Generate article with AI** is an explicit writing request and can consume API credits.

Use **Export snapshots and research** to download raw and processed snapshots, research entries, and their checksums in one JSON backup. Use **Restore backup** to import that file. Restoration verifies every entry before adding files, keeps identical IDs and content once, and rejects conflicting IDs or corrupt data. The backup limit is 80 MiB and 2,000 entries. A snapshot preview can also export a single entry as a restorable backup. Article files, approval records, provider credentials, and usage settings stay outside the archive. Browsing, previews, downloads, and backup operations make no provider calls.

Use **Update Intelligence** on Overview or Intelligence, or **Refresh Intelligence** in the library, to run the same collection pipeline as `python main.py`. The CLI and dashboard save a new verified snapshot and retain the latest valid records when a feed rolls over or a source fails. NVD looks for modifications within the previous 24 hours and uses bounded pagination. RSS and Atom accept recent publication or modification timestamps from approved feeds. The collection status shows missing sources and bounded partial results.

Use **View Snapshot** to inspect the collection date, integrity, source status, and change counts. **Compare Snapshots** reports added, updated, and absent records between two verified collections. Fetch timestamps and KEV catalog revisions alone do not count as record changes. **AI Analyze Snapshot** saves a separate assessment of a bounded selection from the chosen snapshot. Refresh uses no AI, and opening or reloading the dashboard starts neither action.

### Local dashboard

The launcher starts Next.js and FastAPI on `127.0.0.1`. The catalog applies filters before sorting and pagination. If either default port is occupied, set both port overrides to available values before launching and use the resulting dashboard URL.

Use **Update Intelligence** in the dashboard or run `python main.py` in another activated terminal. The CLI and dashboard use the same collection pipeline. It merges recent observations with the newest verified baseline, retains earlier observations, and records source status plus added and updated counts. The dashboard can run offline against existing snapshots. Missing scores display as **Unavailable**, and KEV shows **Listed** or **Unlisted** only when catalog evidence supports that status.

The dashboard lives in `frontend/app/` and the API in `src/api.py`. The CLI calls `src/workflow.py`, which uses `src/collectors/`, `src/normalizers/`, `src/schemas/`, and `src/storage.py`. Local snapshots and generated reports live under `data/`. The Python requirements and hash locks live under `docs/`. Use `npm.cmd run build` to check the frontend build.

| Dashboard page | Purpose |
|---|---|
| Intelligence | Browse the latest verified snapshot. Search and sort records, or filter by source, topic, inclusive UTC publication dates, CVSS severity, EPSS percentage, and KEV status. Send up to eight records from one page to Research or Reports. |
| Snapshots & Research Library | Search historical snapshots and assessments, inspect original JSON and source citations, compare two collections, and export or restore backups. **Analyze this snapshot** explicitly requests AI analysis of the selected collection. |
| Research | Start a cited assessment using a topic, CVEs, or selected records. Successful findings become part of the research history. |
| Reports | Generate technical briefs, executive summaries, or public articles from saved research or fresh inputs. Preview, revise, and export Markdown drafts. |
| Human Review | Inspect the exact Markdown, source evidence, and citation warnings. Approve, reject, or request changes. |
| Publishing | Copy or download approved Markdown and record publication after it takes place externally. |
| Settings | Check AI availability, change the local AI preference, and inspect daily usage. |

The ThreatLens logo opens the Overview. Topic filters use each record's stored intelligence type. The destination checks record selections against the current snapshot. Search, navigation, handoff, comparison, and collection use local logic. Research, drafting, and requested AI revisions require an explicit submission.

### Dashboard screenshots

These captures show the public intelligence catalog from a prior collection.

![Intelligence catalog while a public-source refresh is running](images/collecting-intelligence-api.png)

*Intelligence refresh runs on demand and leaves the saved catalog available while collection is in progress.*

![Public CVE results filtered to high CVSS severity, with EPSS and KEV columns](images/intelligence-filtering.png)

*The Intelligence page filters verified snapshots by source, severity, KEV status, and other metadata before handing selected records to Research or Reports.*

### Run research

Set `OPENAI_API_KEY` and `OPENAI_MODEL` in ThreatLens's existing `.env` file. Use a model your API project can access that supports Responses Structured Outputs. Process environment values take precedence. The server reads settings on first use and reuses its client. Restart it after changing credentials or the model. Set `ai.enabled: false` in `config/settings.yaml` to disable all AI execution.

Open **Research** in the dashboard. Enter a topic of up to 500 characters, select up to eight records, or use both. Starting research sends the topic and bounded excerpts from the matched public-source records to OpenAI. A topic with no local match can still return a general assessment, with the evidence gap shown. The collection pipeline and Intelligence dashboard work without OpenAI credentials.

Results show source-reported facts separately from model assessments. Research returns validated URLs from the matched snapshot records. It uses the original article URL when present, the NVD detail page for NVD CVEs, or the collection URL when a record has no article link. The writer cites evidence IDs, and ThreatLens resolves those IDs to the saved URLs in Markdown. The model has no browsing tools. The application validates citation identifiers, and the cited text still needs human review for what the source actually supports. Each completed run is saved as `data/research/<research-id>.json` with a SHA-256 sidecar.

### Write and revise articles

Generated drafts and AI revisions use one top-level Markdown heading for the report title, with level-two headings for sections and level-three headings for subsections.

Open **Reports**. Select saved research and use **Generate Article from Existing Research**, or enter one or more comma- or space-separated CVEs, a topic, or both and use **Research & Write**. Records sent from Intelligence can also serve as the inputs for **Research & Write**. Choose a technical brief, executive summary, or public article and optionally enter writing instructions. A combined request reuses matching validated research from the current snapshot when available.

Use **Manual Editing** to edit or save a local revision, or enter feedback and explicitly select **Request AI Edits**. Saves create new draft revisions with a reference to the previous draft. The Markdown and checked metadata live in `data/articles/drafts/`.

### Review and record publication

Open **Human Review**, select a draft, and preview its Markdown. Inspect linked evidence and citation warnings, then approve the saved revision or reject it with optional feedback. Approval requires a verified inline citation and References section. Saved article bodies reject HTML, images, and inline links. Use the managed citations for sources. Manual changes create a new revision and revoke an earlier approval. Rejected articles need a new revision before approval. Review history preserves decisions, feedback and content hashes. Only **Request AI Revision** can use API credits in this review workflow.

Approval binds the revision to the SHA-256 of its exact UTF-8 Markdown bytes and writes the finished file to `data/articles/finished/<article-id>.md`. An existing destination or duplicate approved hash blocks the operation. Drafts can be copied or downloaded separately for editing. For a finished or published revision, the review dashboard blocks export if the approved file or references fail revalidation. Publication requires a verified finished revision.

After you publish the approved Markdown externally, open **Publishing**, select the finished article, confirm that you published those exact bytes, and select **Mark as Published**. The application moves the checked file to `data/articles/published/<article-id>.md`. You can record the external HTTPS URL and date. This operation records work you completed outside ThreatLens. It performs no network publishing.

The Settings switch controls new AI requests across Research, historical snapshot analysis, Reports, and AI revisions. The YAML setting must also allow AI. You can still open and manually edit drafts while AI is disabled. The server accepts up to 20 explicit AI requests and reserves up to 30 provider call slots per UTC day. A combined operation reserves two slots if it needs new research. Provider-reported tokens, including tokens from rejected outputs if reported, appear in Settings. Failed requests still consume their reservations. The server rejects reused request IDs and identical submissions within 60 seconds. In-progress requests are allowed to finish when the switch changes.

### Development verification

In a separate fresh Python 3.12.10 environment, install the bootstrap lock as above and use `docs/requirements-dev-lock.txt` for development dependencies.

```powershell
& $python -m pip check
& $python -m compileall -q src scripts tests main.py
& $python -m bandit -r src scripts main.py
& $python -m pytest tests/security/test_ci_evidence.py -v --cov=scripts --cov-branch --cov-report=term-missing --cov-fail-under=98
& $python -m pytest tests/ -v --cov=src --cov=main --cov-branch --cov-report=term-missing --cov-fail-under=98
```

The Phase 8 local run passed 500 tests, including 380 application tests and 120 CI evidence tests. Combined statement and branch coverage was 98.36% for the application and 98.67% for the CI evidence module, exceeding both 98% gates. Bandit, the five Python audits, npm audit, the production build, and independent validation of all nine fresh reports passed. The loopback HTTP checks covered every page and both record handoffs with unchanged AI usage. See the [verification record](docs/development-log.md#local-verification) for scope and results.

The Phase 9 security audit of the Phase 8 workbench passed 506 tests with 98.26% application coverage and 100.00% CI evidence module coverage. Its mocked browser run verified download of the exact approved Markdown and observed only three explicitly requested AI actions. See the [audit findings and verification](docs/development-log.md#phase-8-implementation-audit).

The final MVP verification repeated the 506-test run and both coverage gates, with 98.26% application coverage and 100.00% CI evidence module coverage. It also confirmed the production build, a clean Windows install, loopback startup without credentials, and the display of a newly collected, verified partial snapshot. The [final readiness review](docs/development-log.md#final-release-readiness-review) confirmed zero Bandit findings, zero known vulnerabilities in the Python and npm audits, and acceptance of all nine CI evidence reports. The [setup verification](docs/development-log.md#final-mvp-gates) records the clean install and live collection.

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
| Indirect prompt injection and excessive agency | Research separates instructions from external data and grants the model zero tools |
| Hallucinations and false attribution | Source excerpts appear separately from model judgments, with checked citation IDs and uncertainty labels |
| API abuse | Bounded collection and research requests, output token limits, timeouts and retries |
| Sensitive data exposure | Ignored secrets and sanitized errors; future output filtering |

NVD collects CVEs modified in the trailing 24 hours, with up to eight pages of 250. RSS and Atom use publication and update dates within a 14-day window, with up to 40 items per feed. These bounded windows can leave gaps after downtime, upstream truncation, or an outage. CVE enrichment uses exact identifier matching. Historical correlation, cross-source claim verification, and coordinated rate limits across separate CLI runs remain future work. The project assumes a trusted local workstation and has no strict end-to-end collection deadline, network-level egress enforcement, transactional multi-file persistence, or authenticated snapshot or CI report provenance.

## Development roadmap

### Phase 1 — Intelligence collection and secure foundation
- [x] Repository and local environment
- [x] CISA KEV integration, structured JSON normalization, timestamps and deduplication
- [x] Secure persistence, integrity verification and threat modeling
- [x] Dependency governance and CI/CD security engineering
- [x] NVD, FIRST EPSS, CISA advisories and approved RSS integration
- [ ] Open the release pull request, tag v0.1.0, and publish the release

### Phase 2 — AI analysis
- [x] Connect the Responses API and validate structured research output
- [ ] Incident summarization, CVE/IOC/threat actor extraction
- [x] Research citations and uncertainty labels

### Phase 3 — Agentic workflows
- [ ] LangGraph orchestration and specialized agents
- [x] Local workflow state, persistence and human review
- [ ] Agent failure handling and retries

### Phase 4 — AI security engineering
- [x] Foundational system threat model
- [x] Extend threat model for active AI components
- [x] Separate untrusted input from instructions and run the model with zero tools
- [x] Citation validation, review history and API usage budgets
- [ ] Live model hallucination, attribution and prompt-injection evaluations

### Phase 5 — Dashboard and reporting
- [x] Local Next.js dashboard and loopback API for catalog reads and explicit actions
- [x] Research form and cited results
- [x] Technical briefs, executive summaries and public articles
- [x] Markdown export, review queue and local publication recording

### Phase 6 — Portfolio publication
- [x] Foundational functional/security evaluations and architecture diagrams
- [ ] Complete AI evaluations, record demonstration, publish sanitized portfolio and CGC Research Lab write-up

### Phase 7 - Persistent intelligence and research history

- [x] Verified snapshot fallback, library search, original JSON, backup export and restore
- [x] Research history with snapshot provenance, usage, and linked article status

### Phase 8 - Incremental updates, citation transparency and workbench refinement

- [x] Explicit refresh, incremental merge, deterministic deduplication, and snapshot comparison
- [x] Source-linked citations, reviewer evidence and warnings, and approval tied to exact Markdown
- [x] Seven-page navigation, metadata filters, pagination, and selection handoff
- [x] Operator, architecture, threat model, dependency, and lab documentation
- [ ] Broader source coverage, cross-source claim verification, and production deployment evaluation

### Phase 9 - Security audit and MVP preparation

- [x] Audit the local threat model, model permissions, approval, storage, and dependency controls
- [x] Verify the mocked browser workflow through approval and exact Markdown download
- [x] Prepare the operator guide, architecture, security evidence and portfolio case study
- [ ] Run hosted CI on the proposed release revision and publish the approved release

## Documentation

- [Portfolio overview and synthetic demo](docs/portfolio.md)

- [System architecture](docs/architecture.md)
- [Threat model](docs/threat-model.md)
- [Dependency management](docs/dependency-management.md)
- [Development log](docs/development-log.md)
- [Technical lab write-up](docs/lab-writeup.md)
- [Repository security policy](../../SECURITY.md)
- [Repository license](../../LICENSE)
