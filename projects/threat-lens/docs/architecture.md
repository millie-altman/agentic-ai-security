# ThreatLens — System Architecture

## 1. Document Information

| Attribute | Value |
|---|---|
| Project | ThreatLens |
| Version | 0.1.0 (release target) |
| Organization | Cyber Grad Chronicles |
| Architecture | Modular Python application |
| Environment | Local development; hosted Windows CI |
| Original document | November 25, 2026 |
| Updated | November 28, 2026 |
| Status | Foundational MVP, release preparation |

## 2. System Overview

ThreatLens is a security-focused cyber threat intelligence platform designed to automate intelligence collection, validation, processing, analysis and reporting. The foundational MVP establishes a deterministic pipeline before introducing large language models, autonomous agents, external tools or automated publishing. The application and its independent CI evidence validator provide measurable baselines for future AI functionality.

## 3. Architecture Principles

- Security by design, defense in depth and least privilege.
- Explicit source authorization and untrusted external input handling.
- Data integrity, provenance preservation and deterministic processing.
- Fail-closed behavior for detected validation failures.
- Separation of application, CI orchestration and evidence validation responsibilities.
- Test-driven security engineering and future human oversight of AI intelligence.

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
    C[Operator runs main.py] --> P[Existing collection and verification pipeline]
    P --> D[Processed JSON and SHA-256 sidecars]
    B[Browser] --> W[Next.js on 127.0.0.1:3000]
    W --> A[FastAPI on 127.0.0.1:8000]
    A --> D
```

Next.js fetches intelligence server-side from loopback with caching disabled and a five-second timeout. The browser renders persisted fields as text and exposes HTTPS source links. FastAPI accepts loopback hostnames and exposes no cross-origin permissions.

| Endpoint | Behavior |
|---|---|
| `/health` | Process liveness |
| `/intelligence` | Latest verified snapshot, totals, available sources and a page of records. Optional `q` matches CVE, title, vendor, product or description, and `source` filters by source ID. Results use the record's KEV addition date or publication date, newest first. |
| `POST /research` | Validates the topic and selected record IDs, runs defensive research, and saves a successful result. The Next.js server action supplies a custom request header and JSON body. |
| `GET /editorial`, `GET /drafts/{id}` | Local reads for saved research, draft revisions, and AI usage. |
| `POST /writing`, `POST /writing/edit` | Explicit draft generation and AI revision, subject to the persisted switch, request receipts and budgets. |
| `POST /drafts/manual`, `POST /editorial/ai` | Save a manual revision or update the AI preference locally. |

The API selects a pipeline-generated filename in the configured local processed directory. It uses the existing bounded, checksum-verified and schema-validated storage reader. No snapshot yields an empty result. A missing checksum or failed verification on the newest snapshot yields a sanitized HTTP 503. A read can briefly fail while collection writes the independently atomic JSON and checksum files. Reload after the CLI finishes. The dashboard checks the processed snapshot, while the CLI independently verifies the entire pipeline including the raw catalog.

Overview, Intelligence, Research, Reports, Human Review, and local publication recording are available.

### Research

The research agent checks the selected record IDs against the latest checksum-verified snapshot. It matches exact CVE identifiers and topic terms against authorized KEV, NVD, and RSS records. FIRST EPSS scores become separate evidence citations to preserve their provenance. At most 12 records are included, with bounded excerpts and a 16,000-byte combined prompt budget. Result links are assigned by the application from validated source metadata.

The shared Python client sends one stateless Responses request with `store=False`, a 3,200-output-token budget, HTTPX timeouts of 5 seconds to connect and 20 seconds for other operations, and at most one SDK retry. These are operation timeouts. The model receives instructions separately from the source text and has no tools. The server requires a completed response, validates JSON against the expected schemas, and checks every citation against the supplied evidence IDs. One research request can run at a time per API process.

The API stores successful results and their checksums under `data/research/`. The artifact includes source excerpts, scores, the snapshot name, selected record IDs, model, and creation time. Source-reported evidence and model assessments occupy separate fields. Citation membership checks establish which source the assessment references. Human review is still needed to determine whether the source supports the claim.

### On-demand writing

Explicit POST actions start research, generate a draft from saved research, combine research with writing, or request AI revisions. The combined workflow matches saved research by verified snapshot, topic, identifiers and selections. If it needs new research, it saves the result before writing. The writer loads checksum-verified findings, keeps uncertainty explicit, and resolves its citation IDs through the saved evidence. The application generates source links and rejects model-provided links, unsafe Markdown, and unsupported CVEs.

The shared client runs without tools and uses the same input and output bounds for research and writing. A local SQLite ledger persists the dashboard AI switch and request receipts, rejects duplicates, and enforces UTC-day request and provider-slot limits. The YAML setting remains a server-level gate. GET actions and manual changes never call the provider. Manual editing saves a new immutable Markdown revision and checked metadata to the draft directory.

### Human review and local publication

The loopback review endpoints read draft history and accept explicit approval, rejection, and publication confirmation. Approval includes the selected revision ID and hash shown in the preview. The server verifies both against stored Markdown, writes a finished file exclusively, and records the decision and hash in SQLite. The digest of an active approval is unique across finished and published articles. An edit creates a new revision, removes the previous finished copy, and clears its active approval. The history keeps the original decision and hash.

Publication confirms a prior external action. The server rechecks the active revision, the approved hash, and the finished file before writing exclusively to the published path and removing the finished copy. An optional HTTPS URL and date are stored as metadata. SQLite serializes competing decisions. Failed transitions attempt filesystem rollback, and reads and publication checks surface file and ledger inconsistencies. SQLite and the filesystem do not share a crash-atomic transaction.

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

The collector retrieves the CISA Known Exploited Vulnerabilities catalog, recent NVD publications, and authorized advisory and news feeds. FIRST EPSS enriches the collected CVEs.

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
- NVD requests are spaced by 6.1 seconds without a key and 0.65 seconds with a key, including retries in the same collector instance. One request retrieves up to 250 publications from the past day. CVSS prefers v4.0, v3.1, v3.0, then v2, with primary metrics preferred within a version when present.
- EPSS receives only normalized CVE IDs. Each run is capped at 50 batches of up to 50 CVEs. Only scores for requested IDs are accepted. Probability, percentile and scoring date are stored together.
- RSS and Atom responses are limited to 2 MiB and parsed with DTDs, entities and external references prohibited. Each enabled feed contributes up to 40 dated items from the last 14 days. Entry links must remain on an allowlisted host.
- A collector that times out or receives invalid or unavailable data can fail independently. Healthy sources proceed. A fetched KEV catalog determines membership by exact CVE ID; when KEV collection fails, KEV membership is unavailable. EPSS failure leaves the CVE records intact with missing scores.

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

The most recently collected record is retained for each standardized identity. Records from different sources remain distinguishable. On identical collection timestamps, the first encountered record is retained.

### Integrity verification

The orchestrator checks normalized records against source fields, deterministic identities and provenance. A deep-copied baseline supports independent verification of deduplication identities and content. Detected inconsistencies prevent successful execution.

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

Operational logging uses UTC timestamps and restricts sensitive exception details. It is not an immutable or independently authenticated audit trail. The CI validator has a separate exit-code contract: 0 for accepted evidence, 1 for detected validation or handled input failures.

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
