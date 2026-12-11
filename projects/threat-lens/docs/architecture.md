# ThreatLens — System Architecture

## 1. Document Information

| Attribute | Value |
|---|---|
| Project | ThreatLens |
| Version | 0.1.0 (release target) |
| Organization | Cyber Grad Chronicles |
| Architecture | Next.js workbench and loopback FastAPI with a modular Python pipeline |
| Environment | Local development; hosted Windows CI |
| Original document | November 25, 2026 |
| Foundational CI update | November 28, 2026 |
| Current scope | Phase 9 security audit and portfolio MVP preparation |
| Status | Local MVP release preparation |

## 2. System Overview

ThreatLens is a security-focused cyber threat intelligence platform with a deterministic collection and validation pipeline, persistent local intelligence history, and operator-initiated research and reporting. The model has no tools. The operator reviews exact Markdown and records publication after performing it externally.

## 3. Architecture Principles

- Security by design, defense in depth and least privilege.
- Explicit source authorization and untrusted external input handling.
- Data integrity, provenance preservation and deterministic processing.
- Fail-closed behavior for detected validation failures.
- Separation of application, CI orchestration and evidence validation responsibilities.
- Test-driven security engineering and human oversight of AI-assisted reports.

## 4. Current System Architecture

```mermaid
flowchart TD
    U[Local operator] --> M[Application orchestrator]
    CFG[YAML configuration] --> M
    CFG --> C[Secure HTTP collectors]
    subgraph External[External network]
        CISA[CISA KEV catalog]
        NVD[NVD API and approved RSS feeds]
        EPSS[FIRST EPSS API]
    end
    subgraph Application[ThreatLens application]
        M --> C
        C --> V[Schema validation]
        V --> N[Intelligence normalization]
        N --> IV[Normalization integrity verification]
        IV --> E[CVE enrichment]
        E --> D[Deduplication]
        D --> DV[Deduplication integrity verification]
        DV --> S[JSON storage]
        S --> RV[Round-trip verification]
        RV --> R[Collection summary]
    end
    C <-->|HTTPS| CISA
    C <-->|HTTPS| NVD
    E <-->|HTTPS via shared transport| EPSS
    subgraph Storage[Local filesystem]
        RAW[Source catalog snapshots]
        PROC[Processed intelligence snapshots]
        HASH[SHA-256 checksums]
    end
    S --> RAW
    S --> PROC
    S --> HASH
    RAW --> RV
    PROC --> RV
    HASH --> RV
    R --> U
```

### Local dashboard

```mermaid
flowchart LR
    subgraph Local[Trusted workstation]
        O[Operator] --> B[Next.js workbench]
        B -->|Server-side loopback requests| A[FastAPI]
        O -->|CLI| C[Collection workflow]
        A -->|Explicit refresh| C
        C -->|Merge and verify| S[Raw and processed snapshots]
        S -->|Verified baseline| C
        A -->|Read and compare verified files| S
        A -->|Read and save validated results| R[Research and draft revisions]
        A -->|Reserve AI budget and record review decisions| Q[SQLite workflow state]
        A -->|Approval and publication checks| P[Finished and published Markdown]
    end
    C <-->|Authorized HTTPS| X[Source network]
    A -->|Explicit bounded model action| M[OpenAI Responses]
    M -->|Untrusted response| A
    P -->|Operator export| O
```

`npm.cmd run dev` launches Next.js and FastAPI on loopback. Next.js retrieves intelligence server-side with caching disabled and a five-second timeout. Both listeners check the Host header. FastAPI exposes no cross-origin permissions and rejects mutation requests with a supplied foreign Origin. Loopback server actions and CLI-style requests can omit Origin and still require the explicit JSON request header. The catalog applies metadata and keyword filters before pagination. Topics use the stored intelligence type. Publication date bounds are inclusive UTC dates. The default order uses KEV addition date where present and publication date otherwise.

| Route or operation | Behavior |
|---|---|
| `GET /health`, `GET /intelligence` | Liveness and a verified catalog page, including source options and match counts. |
| Library reads and downloads | Browse raw, processed and research artifacts, compare snapshots and export original JSON or backups. |
| Collection refresh and backup restore | Explicit local writes using configured collectors or a validated backup manifest. |
| `POST /research` and historical snapshot analysis | Explicit AI assessment. Catalog handoffs bind selected IDs to the current snapshot. Historical analysis uses its own selected verified snapshot. |
| `GET /editorial`, `GET /drafts/{id}` | Saved research, draft revisions and AI usage. |
| `POST /writing`, `POST /writing/edit` | Explicit drafting and revision, subject to the AI switch and budgets. |
| `POST /drafts/manual`, `POST /editorial/ai` | Save a local draft revision or update the local AI preference. |
| Review and publication actions | Check revision, citations and exact bytes before state transitions. |

The catalog selects the newest verified processed snapshot and falls back to an earlier verified file when necessary. An absent catalog produces an empty result. When all candidates fail verification the API returns a sanitized error. The library indexes existing files on demand and reads both historical list-format snapshots and collections with source statuses and change metadata.

See the [dashboard page guide](../README.md#local-dashboard) for the seven navigation destinations and operator actions.

### Research

The research agent checks the selected record IDs against the latest checksum-verified snapshot. It matches exact CVE identifiers and topic terms against authorized KEV, NVD, and RSS records. FIRST EPSS scores become separate evidence citations to preserve their provenance. At most 12 records are included, with bounded excerpts and a 16,000-byte combined prompt budget. Result links are assigned by the application from validated source metadata.

The shared Python client sends one stateless Responses request with `store=False`, a 3,200-output-token budget, HTTPX timeouts of 5 seconds to connect and 20 seconds for other operations, and at most one SDK retry. These are operation timeouts. The model receives instructions separately from the source text and has no tools. The server requires a completed response, validates JSON against the expected schemas, and checks every citation against the supplied evidence IDs. One research request can run at a time per API process.

The API stores successful results and their checksums under `data/research/`. The artifact includes source excerpts, scores, the snapshot name, selected record IDs, model, and creation time. Source-reported evidence and model assessments occupy separate fields. Citation membership checks establish which source the assessment references. Human review is still needed to determine whether the source supports the claim.

### On-demand writing

Explicit POST actions start research, generate a draft from saved research, combine research with writing, or request AI revisions. The combined workflow matches saved research by verified snapshot, topic, identifiers and selections. If it needs new research, it saves the result before writing. The writer loads checksum-verified findings, keeps uncertainty explicit, and resolves its citation IDs through the saved evidence. The application generates source links and rejects model-provided links, unsafe Markdown, and unsupported CVEs.

The shared client runs without tools and uses the same input and output bounds for research and writing. A local SQLite ledger persists the dashboard AI switch and request receipts. It rejects reused request IDs and equivalent operation payloads submitted within 60 seconds. Each UTC day allows 20 requests and 30 reserved call slots. One operation can reserve two slots when it needs both fresh research and writing. Token totals reflect provider-reported usage. The YAML setting remains a server-level gate. GET actions and manual changes never call the provider. Manual editing saves a new immutable Markdown revision and checked metadata to the draft directory. Manual and generated article bodies share the same active Markdown check. The preview renders text and validated citation links rather than interpreting arbitrary Markdown.

### Human review and local publication

The review UI shows clickable source references, available publication and retrieval dates, and warnings for uncited paragraphs and unsupported CVEs. The server checks citation identifiers and destinations against saved authorized evidence. Approval and publication require a verified inline citation and checked References section. The loopback review endpoints read draft history and accept explicit approval, rejection, and publication confirmation. Approval includes the selected revision ID and hash shown in the preview. The server verifies both against stored Markdown, writes a finished file exclusively, and records the decision and hash in SQLite. The digest of an active approval is unique across finished and published articles. An edit creates a new revision, removes the previous finished copy, and clears its active approval. The history keeps the original decision and hash.

Publication confirms a prior external action. The server rechecks the active revision, the approved hash, and the finished file before writing exclusively to the published path and removing the finished copy. An optional HTTPS URL and date are stored as metadata. Before approved export, the review response rechecks both the finished or published file and the references. The browser download uses the exact saved Markdown. SQLite serializes competing decisions. Failed transitions attempt filesystem rollback, and reads and publication checks surface file and ledger inconsistencies. SQLite and the filesystem do not share a crash-atomic transaction.

### MVP operator workflow

```mermaid
flowchart LR
    U[Operator] -->|Refresh| C[Authorized public collectors]
    C --> S[Verified persistent snapshot]
    S --> L[Intelligence and library]
    L -->|Select inputs| R[Research or Reports]
    R -->|Explicit research| A[Tool-free OpenAI Responses API]
    A --> E[Validated research with citations]
    E -->|Explicit writing or AI revision| A
    A --> D[Checked Markdown revision]
    D --> H[Operator reviews citations and exact bytes]
    H -->|Approve revision and digest| F[Finished Markdown]
    F -->|Copy or download| M[Manual external publication]
    M -->|Operator confirms| P[Local published record]
```

Selecting records, opening research history, previewing Markdown, and manually editing or approving a draft do not start the model. The collection path uses CISA KEV, NVD, FIRST EPSS, CISA advisories and Cisco Talos. The OpenAI Responses request is the only inference integration. Publication confirmation records local state and optional external metadata. The workbench does not contact a publishing service.

![Intelligence catalog showing public CVEs, source provenance, and enrichment fields](../images/intelligence-preview.png)

*The catalog presents source, CVSS, EPSS, and KEV fields from the latest verified snapshot. Selecting records hands their IDs and snapshot to Research or Reports.*

Use [the operator setup](../README.md#getting-started) for loopback startup and the [Phase 9 audit record](development-log.md#phase-8-implementation-audit) for verified safeguards. The MVP assumes one trusted workstation. Multi-user access, durable background scheduling, and independent claim verification remain future work.

## 5. Component Responsibilities

| Component | Implementation | Responsibility |
|---|---|---|
| CLI entry point | `main.py` | Configures logging, prints summaries, and maps failures to exit codes |
| Application orchestration | `src/workflow.py` | Coordinates collection and independent integrity verification |
| Local intelligence API | `src/api.py` | Serves paginated, verified snapshot records |
| Local dashboard | `frontend/app/` | Displays the catalog and planned workflow stages |
| Configuration | `src/config_loader.py` | Loads configuration and validates authorized sources |
| Collection | `src/collectors/cisa_collector.py` | Retrieves and validates external vulnerability intelligence |
| Schemas | `src/schemas/intelligence.py` | Structured, validated data contracts |
| Normalization | `src/normalizers/normalizer.py` | Standardizes source intelligence |
| Deduplication | `src/normalizers/deduplicator.py` | Removes duplicate identities while preserving source distinctions |
| Persistence | `src/storage.py` | Stores and reloads intelligence snapshots |
| Future AI integration | `src/agents/`, `src/llm.py` | Reserved for agent and model integration |
| Automated verification | `tests/` | Functional, security and failure behavior testing |
| CI orchestration | `../../.github/workflows/threatlens-ci.yml` | Provisions environments, executes assessments and retains evidence |
| CI evidence validation | `scripts/validate_ci_evidence.py` | Independently validates expected reports and security thresholds |
| CI validator tests | `tests/security/test_ci_evidence.py` | Unit and integration verification of evidence acceptance and rejection |

## 6. Intelligence Collection

The collector retrieves the CISA Known Exploited Vulnerabilities catalog, recently modified NVD CVEs, and authorized advisory and news feeds. FIRST EPSS enriches the collected CVEs.

| Source | Status | Configured trust classification |
|---|---|---|
| CISA KEV | Enabled | High |
| NIST NVD | Enabled | High |
| CISA cybersecurity advisories | Enabled | High |
| FIRST EPSS | Enabled | High |
| Cisco Talos Blog | Enabled | Medium |

Trust classifications represent configured reputation, not the accuracy, authenticity or safety of individual claims. All external content remains untrusted.

### Collection controls

- HTTPS-only validation, exact hostname allowlisting, standard HTTPS port restrictions and prohibition of embedded credentials.
- Disabled redirects and environment-derived HTTP proxy configuration; TLS certificate verification.
- Bounded retries and delays, response size limits, content type and encoding restrictions, Content-Length validation.
- Duplicate JSON key and invalid JSON constant rejection, schema validation, duplicate CVE detection and catalog count verification.
- NVD requests are spaced by 6.1 seconds without a key and 0.65 seconds with a key, including retries in the same collector instance. One page contains up to 250 CVEs modified in the trailing 24 hours. The collector reads up to eight pages and marks a truncated collection as partial. CVSS prefers v4.0, v3.1, v3.0, then v2, with primary metrics preferred within a version when present.
- EPSS receives only normalized CVE IDs. Each run is capped at 50 batches of up to 50 CVEs. Only scores for requested IDs are accepted. Probability, percentile and scoring date are stored together.
- RSS and Atom responses are limited to 2 MiB and parsed with DTDs, entities and external references prohibited. Each enabled feed contributes up to 40 dated items from the last 14 days. Entry links must remain on an allowlisted host.
- A collector that times out or receives invalid or unavailable data can fail independently. Healthy sources proceed. A fetched KEV catalog determines membership by exact CVE ID; when KEV collection fails, fresh observations may have unknown membership and retained observations can carry earlier values. EPSS failure leaves CVE records intact and the merge can reuse a previous score.

| Resource setting | Value |
|---|---|
| HTTP request timeout | 30 seconds |
| Maximum retries | 3 |
| Maximum attempts | 4 |
| Initial retry delay | 2 seconds |
| Maximum response size | 20 MiB |
| Automatic redirects | Disabled |
| TLS verification | Enabled |

The HTTP timeout is not a guaranteed end-to-end execution deadline. URL authorization is not network-level egress enforcement.

## 7. Intelligence Processing

### Normalization

Validated source records become standardized intelligence objects preserving CVE identifiers, titles, descriptions, vendor/product information, known exploitation status, ransomware association, remediation requirements and deadlines, source notes and references, CWE classifications, source identifiers, catalog versions, publication timestamps and collection timestamps.

Deterministic UUID5 identities are source-specific. Unknown severity remains explicitly unknown. AI analysis and human review flags remain false for collected records.

### Deduplication

The pipeline retains one record per source ID and UUID. The incremental merge uses the precedence rules below.

### Integrity verification

The orchestrator checks normalized records against source fields, deterministic identities and provenance. A deep-copied baseline supports independent verification of deduplication identities and content. Detected inconsistencies prevent successful execution.

### Incremental collection and snapshot comparison

The full workflow uses the latest verified collection as its baseline. CISA KEV supplies the catalog. NVD requests records modified in the preceding 24 hours with up to eight pages of 250. RSS and Atom use bounded recent publication and update dates. Exact CVE matching enriches records with FIRST EPSS and KEV metadata. Deduplication keys on source ID and record UUID, preserving separate observations about the same CVE from different sources. When both observations have different upstream update timestamps, the newer timestamp wins. Otherwise, the later collection timestamp wins, with the first observation retained on a tie.

The merge retains earlier observations when a feed rolls over or a source fails. It can carry forward the last observed EPSS score, whose scoring date remains visible. Source statuses and partial collection flags qualify freshness. The comparison reports additions, updates, and records absent from the comparison target. Its content comparison ignores fetch-only metadata. This bounded merge provides history without a durable upstream cursor or guaranteed backfill.

## 8. Intelligence Storage

The MVP uses local JSON snapshots rather than a database.

```text
data/
├── raw/
│   ├── cisa_kev_<timestamp>_<uuid>.json
│   └── cisa_kev_<timestamp>_<uuid>.sha256
└── processed/
    ├── intelligence_<timestamp>_<uuid>.json
    └── intelligence_<timestamp>_<uuid>.sha256
```

Controls include unique filenames, atomic individual writes, SHA-256 generation and verification, path traversal restrictions, bounded snapshot reads, JSON and schema validation on reload, overwrite prevention and round-trip content verification.

Source snapshots are serialized validated data, not necessarily byte-for-byte HTTP responses. Checksums detect changes relative to the stored checksum; they are not digital signatures or independent source authentication. Individual atomic writes do not make an entire run transactional. Failed-run snapshots may remain on disk.

New snapshot payloads and sidecars are written to temporary files in the target directory. The writer flushes each file, then publishes it with an exclusive hard link. A destination that appears after the initial check is preserved. The payload and its sidecar remain separate operations. Backup restoration also uses exclusive links.

Research artifacts retain the snapshot name, evidence and usage. Drafts link to research by ID. The library follows these links to article state. Backup restore validates file identifiers, paths, digests, schemas, authorized source references and conflicts. Identical existing files are reused.

## 9. Trust Boundaries

| Boundary | Description and controls |
|---|---|
| TB-01 External network | Transport, source authorization, resource and schema checks separate providers from the application. |
| TB-02 External data processing | External content is data, not executable instructions. |
| TB-03 Filesystem | Checksums and schemas are verified before stored data is accepted. |
| TB-04 Operator/configuration | The MVP assumes a trusted operator, dependencies and local environment; OS permissions matter. |
| TB-05 Research model | Explicit local research requests send a bounded topic and authorized excerpts to OpenAI. Structured output and citation checks run before local persistence. |

### CI-specific trust surfaces (supplemental)

The following are supplemental architectural surfaces, not new STRIDE threat identifiers: repository/workflow to hosted runner; package and action distribution to isolated environments; assessment tools to evidence validator; runner to artifact retention. Hash locks, action SHA pins, read-only repository permissions and report validation reduce risk but do not establish a fully trusted runner or authenticated evidence provenance. Reconcile these surfaces with the existing [threat model](threat-model.md) during release review.

## 10. Error Handling and Logging

| Application exit code | Meaning |
|---|---|
| 0 | Successful execution |
| 1 | Configuration failure |
| 2 | Collection failure |
| 3 | Storage failure |
| 4 | Pipeline integrity failure |
| 5 | Unexpected failure |
| 130 | Operator interruption |

Operational logging uses UTC timestamps and restricts sensitive exception details. Next.js development request URL and server-function invocation logging are disabled so search parameters and action arguments stay out of those traces. It is not an immutable or independently authenticated audit trail. The CI validator has a separate exit-code contract: 0 for accepted evidence, 1 for detected validation or handled input failures.

## 11. Technology Stack

| Implemented technology | Purpose |
|---|---|
| Python 3.12.10 | Runtime |
| HTTPX | HTTP collection |
| Pydantic | Data modeling and validation |
| PyYAML | Configuration loading |
| JSON / SHA-256 | Persistence and integrity checks |
| pytest / RESPX | Automated tests and mocked HTTP |
| coverage.py / pytest-cov | Statement and branch coverage |
| Bandit | Static security analysis |
| pip-tools / pip | Hash-locked dependency generation and installation |
| pip-audit | Known vulnerability assessment |
| defusedxml | Hardened CI XML parsing |
| Git / GitHub Actions | Version control and hosted CI |

The local dashboard uses Next.js and React with a FastAPI backend served by Uvicorn. Feedparser and defusedxml support feeds. Planned technologies include an LLM provider, LangGraph, SQLite, Docker and optional n8n automation.

## 12. Verification Baseline

### Historical application baseline — November 25, 2026

| Metric | Result |
|---|---:|
| Application tests | 231 (65 functional, 166 security-focused) |
| Statements covered | 570/574 |
| Branches covered | 135/136 |
| Combined coverage | 99.30% |
| Bandit lines scanned | 1,260 |
| Bandit findings | 0 |
| Live records collected and verified | 1,805 |
| Live execution time | 2.45 seconds |
| Application exit code | 0 |

### Hosted CI baseline — November 28, 2026

| Metric | Result |
|---|---:|
| Application tests | 231 |
| CI module tests | 120 |
| Total passing tests | 351 |
| Failures / skips | 0 / 0 |
| Application combined coverage | 99.30% |
| CI module statements covered | 187/189 |
| CI module branches covered | 35/36 |
| CI module combined coverage | 98.67% |
| Bandit lines scanned / findings | 1,672 / 0 |
| Known dependency vulnerabilities reported | 0 across five hosted audits |
| Positive evidence reports | 9/9 |
| Controlled incomplete-evidence test | Rejected, exit code 1 |

These are point-in-time observations recorded in the development log, not guarantees of security or future performance.

### Phase 8 local verification

The local run passed 500 tests with 98.36% application coverage and 98.67% CI evidence module coverage. The production build and loopback HTTP checks passed. The [development log](development-log.md#local-verification) records the full evidence bundle and test boundaries.

## 13. Future Agentic Architecture

```mermaid
flowchart TD
    A[Authorized intelligence sources] --> B[Secure intelligence pipeline]
    B --> C[Verified intelligence records]
    C --> O[Agentic orchestrator]
    O --> V[Verification agent]
    O --> AN[Analysis agent]
    O --> E[Enrichment agent]
    O --> R[Risk assessment agent]
    V --> Q[Evidence and quality validation]
    AN --> Q
    E --> Q
    R --> Q
    Q --> RP[Reporting agent]
    RP --> H[Human review and approval]
    H --> T[Technical CTI report]
    H --> EX[Executive intelligence brief]
    H --> P[Public cyber advisory]
    H --> CGC[CGC research article]
```

Future AI components must operate within explicitly defined permissions, resource budgets, data handling restrictions and approval boundaries. Retrieved intelligence must never receive instructional authority over agents or tools. The diagram is a proposal, not implemented execution behavior.

## 14. Architecture Limitations

- CVE enrichment matches identifiers across sources. Cross-source claim verification and historical correlation are future work.
- No transactional multi-file persistence, authenticated snapshots or strict overall collection deadline.
- No network-level egress enforcement; local filesystem security depends partly on OS permissions.
- AI execution is limited to explicitly requested research, writing, and AI revisions. Human approval and publication recording run locally. Automated external publishing remains future work.
- Production deployment has not been evaluated.
- CI currently targets Windows; dependency lock portability has not been established across platforms.
- CI evidence is not cryptographically authenticated; the validator assumes trusted code and runner execution.
- The application test baseline verifies quantity, not individual test identities. Two CI module statements and one branch outcome remain uncovered.
- Known-vulnerability audits and static analysis cannot establish absence of vulnerabilities; residual supply-chain risk remains.

## 15. Architecture Evolution

Future development will extend the deterministic foundation through AI-assisted analysis, specialized agents, evidence-backed reporting, adversarial evaluations and human-supervised workflows. Changes must be accompanied by updated threat models, regression tests and documented security decisions. See the [README roadmap](../README.md).

## 16. CI/CD Security Architecture

The hosted workflow uses Windows Server 2022, PowerShell, a 15-minute job timeout, read-only repository contents permission, SHA-pinned actions and checkout without persisted credentials. It triggers on matching ThreatLens changes on main and `feature/threatlens-*`, relevant pull requests to main, and manual dispatch. Concurrency cancels superseded runs. CI does not perform a live CISA collection or require LLM secrets.

```mermaid
flowchart TD
    G[Repository and pinned workflow] --> P[Verify Python; create isolated environments]
    P --> B[Install hash-pinned bootstrap]
    B --> R[Runtime lock installation]
    B --> D[Development lock installation]
    R --> K[Dependency consistency checks]
    D --> K
    K --> A[Five dependency audits]
    A --> S[Compile and Bandit]
    S --> T[CI module tests and 98% coverage gate]
    T --> F[Full regression and application 98% gate]
    F --> E[Independent evidence validator]
    L[Committed dependency locks] --> E
    E -->|Accepted| OK[Successful verification]
    E -->|Rejected| NO[Nonzero exit; failed job]
    A -. reports .-> U[Artifact upload on success or failure]
    S -. reports .-> U
    T -. reports .-> U
    F -. reports .-> U
    E -. completion .-> U
```

### Dependency governance

Bootstrap, runtime and development locks pin versions and hashes. Wheel-only, no-cache installation and pip consistency checks are used in separate environments. The three lock audits use `--require-hashes --disable-pip --strict`; the two installed-environment audits target the corresponding interpreters. See [dependency management](dependency-management.md).

### Mandatory evidence inventory

| Report | Validator expectation |
|---|---|
| `bootstrap-audit.json` | Exact bootstrap inventory (pip) |
| `runtime-lock-audit.json` | Exact runtime lock inventory |
| `development-lock-audit.json` | Exact development lock inventory |
| `runtime-environment-audit.json` | Exact merged bootstrap/runtime inventory |
| `development-environment-audit.json` | Exact merged bootstrap/development inventory |
| `bandit-report.json` | Positive scanned LOC; no findings, errors, skips or suppressions |
| `pytest-results.xml` | Successful tests, no skips, at least 231 application tests independent of CI module tests |
| `coverage.xml` | Application combined coverage at least 98% |
| `ci-module-coverage.xml` | CI module combined coverage at least 98% |

The validator rejects empty, missing, malformed or inconsistent evidence; dependency assessments must contain no skipped or vulnerable packages. It uses bounded report reads, strict JSON parsing and defusedxml with DTDs, entities and external references forbidden. The validator is a separate policy module, not an independent security authority or cryptographic attestation service.

### Evidence retention and controlled failure

Reports are uploaded using `always()` with 14-day retention; incomplete bundles may exist after a failed job. Artifact presence is not proof of workflow success. The controlled hosted test replaced the bootstrap audit with an empty dependency list on a disposable branch. The validator rejected it with exit code 1 and the report bundle was preserved. This verifies fail-closed behavior for that scenario. The temporary injection is not part of the release workflow.

The five documented findings TL-SCA-001 and TL-CI-001 through TL-CI-004 have recorded remediation evidence; see [development log](development-log.md). This does not eliminate the broader supply-chain risks identified in the threat model.
