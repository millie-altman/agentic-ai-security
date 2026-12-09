# ThreatLens — Building a Secure Foundation for Agentic Threat Intelligence

**Technical lab / portfolio case study**  
Cyber Grad Chronicles · Agentic AI Security Lab  
**Status:** Phase 8 local workbench update | Original Phase 1 baseline dated November 28, 2026 | Release preparation

## Abstract

ThreatLens is a modular cyber threat intelligence platform designed to evolve into a human-supervised agentic AI research assistant. Rather than introducing autonomous agents at the outset, this lab establishes a deterministic intelligence pipeline with explicit trust boundaries, structured data contracts, secure persistence and independent security evidence validation. The initial implementation collects the CISA Known Exploited Vulnerabilities (KEV) catalog, normalizes and deduplicates its records, and verifies stored snapshots before reporting success. This case study documents the engineering decisions, adversarial tests, remediation work and limitations of that foundation.

## 1. Research motivation and objectives

Threat intelligence research involves repetitive collection, inconsistent source formats and the need to distinguish evidence from speculation. AI may reduce that workload, but it also introduces risks including indirect prompt injection, unsupported attribution and excessive tool permissions. The central research question is: how can a deterministic, security-tested intelligence foundation reduce avoidable risks before AI-assisted analysis is introduced?

The original proposal has three objectives: a personal research assistant, an accessible public educational resource and a professional demonstration of cybersecurity, automation and agentic AI engineering. Phase 1 focuses on trustworthy processing mechanics rather than AI-generated conclusions.

## 2. Phase 1 scope and methodology

The lab uses Python 3.12.10, HTTPX, Pydantic, YAML configuration and local JSON storage. CISA KEV is the only enabled source. External data is treated as untrusted, even when the source has a high configured trust classification. The application validates source authorization, transport and response limits, data structure, normalization, deduplication and persistence integrity. AI analysis, autonomous tools and publication are explicitly outside the current release scope.

The engineering methodology combines incremental implementation, functional regression tests, adversarial input tests, STRIDE threat modeling, static analysis, dependency audits and hosted CI verification. See [architecture](architecture.md), [threat model](threat-model.md) and [development log](development-log.md) for implementation details.

## 3. Implementation and security design

```mermaid
flowchart LR
    A[CISA KEV] --> B[Secure collection]
    B --> C[Schema validation]
    C --> D[Normalize and deduplicate]
    D --> E[JSON snapshots and checksums]
    E --> F[Reload and integrity verification]
```

The pipeline uses source-specific UUID5 identities, UTC timestamps and provenance fields. Deduplication preserves the most recently collected record and retains the first record on a timestamp tie. The storage layer uses unique filenames, atomic individual writes, SHA-256 sidecars and validation on reload. Application orchestration compares normalized and deduplicated data with expected source content and verifies round-trip equality.

A key distinction is that integrity checking is not source authentication. The stored catalog is a serialization of validated data rather than a byte-for-byte HTTP capture; a checksum cannot establish authenticity if an attacker can replace both the file and its checksum.

## 4. DevSecOps case study: incomplete evidence

During CI development, an audit of the bootstrap dependency lock returned an empty dependency inventory with exit code 0. A successful tool exit and zero reported vulnerabilities were therefore insufficient evidence of a successful assessment (TL-CI-001).

The remediation used explicit locked dependency collection with `pip-audit --disable-pip`, and introduced a separate evidence validator to compare audit inventories with expected locks. The validator also checks static analysis results, regression test counts and combined coverage. Secure XML parsing with defusedxml and support for pinned dependency extras addressed additional findings during implementation.

A controlled hosted negative test on a disposable branch replaced the valid bootstrap report with an empty inventory after the normal assessments completed. The independent validator returned:

```text
CI evidence validation failed: Empty or invalid dependency assessment: bootstrap-audit.json
```

Expected and observed exit code: `1`. This demonstrates fail-closed behavior for the tested incomplete-evidence scenario, not immunity to all CI/CD compromises.

## 5. Preliminary results

| Assessment | Recorded result |
|---|---:|
| Historical live CISA KEV records collected and reloaded | 1,805 |
| Historical live execution (Nov 25) | 2.45 s |
| Application regression tests | 231 |
| CI security module tests | 120 |
| Total tests passed | 351 |
| Application combined coverage | 99.30% |
| CI module combined coverage | 98.67% |
| Bandit findings | 0 across 1,672 lines |
| Known vulnerabilities reported by hosted audits | 0 |
| Positive evidence bundle | 9 reports |
| Controlled hosted negative test | Expected rejection observed |

The hosted baseline is dated November 28, 2026. Results are point-in-time observations, not a guarantee of security or future performance.

## 6. Historical limitations and early extensions

Phase 1 does not implement cross-source verification, AI analysis, autonomous agents or production deployment. Network-level egress enforcement, authenticated evidence, transactional persistence and strict end-to-end deadlines remain open design considerations. The hosted CI baseline is Windows-specific; the regression baseline verifies test quantity, not individual test identities.

Phase 2 will investigate constrained AI-assisted analysis over validated records, structured outputs, evidence-backed claims and explicit uncertainty. Future agentic workflows will require separate threat modeling, adversarial evaluations, resource budgets and human approval boundaries.

The December 2026 dashboard exposes the deterministic collection output through a read-only, loopback API. The interface gives operators access to provenance and remediation fields and identifies the planned agent and review stages. This is an extension of the workbench and is outside the historical hosted results above.

The collection extension adds recent NVD CVEs, CISA advisories, authorized RSS, and FIRST EPSS enrichment. Matching EPSS or KEV by CVE ID establishes the association with that identifier. Claims in the feed entries still require independent verification.

The research extension adds operator-initiated assessment over verified snapshots. It measures reliable parsing and citation membership with mocked provider responses. The completed tests do not measure a live model's analytical accuracy or its resistance to adversarial content.

The writing workflow extends the same boundary to draft generation and requested revisions. Manual edits and article previews run without the model. Local draft revisions remain unapproved, and the approval and publication stages are reserved for future work.

## 7. Draft completion notes

Before publication, add sanitized screenshots or diagrams, final release commit/tag, reproducibility results, and references to the final release evidence. Expand the findings discussion and AI evaluation plan as subsequent phases are completed. Do not describe planned AI controls as implemented.

## 8. Phase 8 case study update

The workbench extends the original deterministic pipeline through a local collection, research, drafting and review workflow. **Update Intelligence** applies the same collection pipeline as the CLI. Bounded NVD and feed windows merge into the most recent verified baseline by source-specific identity. Earlier observations remain available when a source fails or ages out of a feed. The library reopens persistent snapshots and saved findings, compares changes, and shows the collection and citations behind research and articles.

The interface uses deterministic metadata for catalog search, classification, sorting and filtering. The operator can pass selected records to Research or Reports. Opening either page waits for a deliberate AI request. The Responses client receives bounded excerpts, has zero tools and returns data checked by schemas and citation rules. SQLite records daily reservations and suppresses duplicate requests. The local settings switch and YAML setting both gate execution.

```mermaid
flowchart LR
    S[Authorized inputs] --> V[Verified snapshot history]
    V --> L[Local catalog and comparison]
    V --> R[Explicit AI research]
    R --> D[Saved evidence and cited drafts]
    D --> H[Human checks excerpt, claim and revision]
    H -->|Hash-bound approval| F[Finished Markdown]
    F -->|Operator exports and confirms| P[Recorded publication]
```

The reviewer inspects source dates, cited excerpts and warnings before approving the exact Markdown. References come from stored evidence, and edits invalidate active approval. The local Publishing page exports Markdown and records an external publication reported by the operator.

The regression suite checks deterministic controls with fixtures and mocks. The local frontend build and HTTP checks exercise the workbench and leave the AI usage ledger unchanged. See the [Phase 8 verification record](development-log.md#phase-8-workbench-and-documentation) for results. Prior hosted and live-collection results belong to the historical baselines above.

The lab still requires a systematic evaluation of live model accuracy, injection resistance and reviewer effectiveness. Source authorization and citation membership establish traceability. A reviewer must still decide whether the evidence supports the claim. Complete backfill, authenticated provenance, deployment hardening and a final portfolio release remain future work.

## References

- [CISA Known Exploited Vulnerabilities Catalog](https://www.cisa.gov/known-exploited-vulnerabilities-catalog)
- [ThreatLens system architecture](architecture.md)
- [ThreatLens threat model](threat-model.md)
- [Dependency governance](dependency-management.md)
- [Development and verification history](development-log.md)
