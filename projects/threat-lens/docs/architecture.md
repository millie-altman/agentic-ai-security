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
    CFG --> C[Secure CISA collector]
    subgraph External[External network]
        CISA[CISA KEV catalog]
    end
    subgraph Application[ThreatLens application]
        M --> C
        C --> V[Schema validation]
        V --> N[Intelligence normalization]
        N --> IV[Normalization integrity verification]
        IV --> D[Deduplication]
        D --> DV[Deduplication integrity verification]
        DV --> S[JSON storage]
        S --> RV[Round-trip verification]
        RV --> R[Collection summary]
    end
    C <-->|HTTPS| CISA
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

## 5. Component Responsibilities

| Component | Implementation | Responsibility |
|---|---|---|
| Application orchestration | `main.py` | Coordinates execution and integrity verification |
| Configuration | `src/config_loader.py` | Loads configuration and validates authorized sources |
| Collection | `src/collectors/cisa_collector.py` | Retrieves and validates external vulnerability intelligence |
| Schemas | `src/schemas/intelligence.py` | Structured, validated data contracts |
| Normalization | `src/processing/normalizer.py` | Standardizes source intelligence |
| Deduplication | `src/processing/deduplicator.py` | Removes duplicate identities while preserving source distinctions |
| Persistence | `src/storage/json_storage.py` | Stores and reloads intelligence snapshots |
| Automated verification | `tests/` | Functional, security and failure behavior testing |
| CI orchestration | `../../.github/workflows/threatlens-ci.yml` | Provisions environments, executes assessments and retains evidence |
| CI evidence validation | `scripts/validate_ci_evidence.py` | Independently validates expected reports and security thresholds |
| CI validator tests | `tests/security/test_ci_evidence.py` | Unit and integration verification of evidence acceptance and rejection |

## 6. Intelligence Collection

The MVP retrieves the Cybersecurity and Infrastructure Security Agency Known Exploited Vulnerabilities catalog.

| Source | Status | Configured trust classification |
|---|---|---|
| CISA KEV | Enabled | High |
| NIST NVD | Disabled | High |
| CISA cybersecurity advisories | Disabled | High |

Trust classifications represent configured reputation, not the accuracy, authenticity or safety of individual claims. All external content remains untrusted.

### Collection controls

- HTTPS-only validation, exact hostname allowlisting, standard HTTPS port restrictions and prohibition of embedded credentials.
- Disabled redirects and environment-derived HTTP proxy configuration; TLS certificate verification.
- Bounded retries and delays, response size limits, content type and encoding restrictions, Content-Length validation.
- Duplicate JSON key and invalid JSON constant rejection, schema validation, duplicate CVE detection and catalog count verification.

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
| TB-05 Future AI execution | Reserved for LLMs, agents, retrieval and tool execution; inactive in v0.1.0. |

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

Planned technologies include OpenAI API or alternative LLM provider, LangGraph, SQLite, Feedparser-based RSS collection, Streamlit, Docker and optional n8n automation. Feedparser is present as a dependency but RSS collection is not operational.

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

- Only one operational intelligence source; no cross-source verification or historical correlation.
- No transactional multi-file persistence, authenticated snapshots or strict overall collection deadline.
- No network-level egress enforcement; local filesystem security depends partly on OS permissions.
- AI analysis, agent execution and automated publication are not implemented; configuration policy flags are not all active controls.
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
