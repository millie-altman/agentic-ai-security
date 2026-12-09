# ThreatLens — Development Log (Condensed)

**Project:** ThreatLens, a security-first threat intelligence pipeline, part of the Agentic AI Security Lab
**Date:** November 25, 2026
**Branch:** `feature/threatlens-mvp`
**Stack:** Python 3.12.10, HTTPX, Pydantic, PyYAML, pytest, coverage.py, Bandit, pip-audit, pip-tools (hash-locked dependencies)

---

## 1. Summary

ThreatLens is built deterministic-first: a secure, fully tested intelligence pipeline comes **before** any AI or agentic functionality. External intelligence is treated as untrusted data at every stage, and AI features stay disabled until the foundation is verified.

**Where it stands (end of Phase 1D.1):**

| Metric | Result |
|---|---:|
| Automated tests | 231 / 231 passing |
| Statement / branch / combined coverage | 99% / 99% / 99.30% combined (98% minimum threshold proposed) |
| Bandit findings (1,260 lines scanned) | 0 |
| pip-audit known vulnerabilities (all 7 assessment targets) | 0 |
| Hash-pinned lock file entries | 997 |
| Clean-environment rebuilds verified | Runtime, development, remediated runtime |
| Live CISA KEV records processed | 1,805 |
| End-to-end pipeline time | 2.20–2.27 s (clean environments) |
| Pipeline exit code | 0 (SUCCESS) |

---

## 2. Pipeline Architecture

```
CISA KEV (HTTPS) → Collector → Schema validation → Normalizer → Deduplicator → JSON storage (+SHA-256) → Reload & verify
                   └──────────── orchestrated by main.py, with logging, stats, and exit codes ────────────┘
```

**Core design principles**

- Centralized, allowlisted source configuration (HTTPS only, exact hostnames, fail-closed)
- Structured data contracts (Pydantic) with provenance, UTC timestamps, and human-review defaults
- Deterministic UUID5 record IDs, enabling idempotent processing and deduplication
- Bounded resources: response size, retries, delays, file sizes
- Evidence preservation: raw and processed snapshots stored separately, integrity-checked

---

## 3. Phase 1B: Building the Pipeline

| Phase | What was built | Tests added | Cumulative tests |
|---|---|---:|---:|
| **1A** Project init | Modular repo, Python 3.12 venv, `.gitignore` for secrets/data/IDE, feature branch | n/a | n/a |
| **1B.1** Planning | Source allowlists, request limits, untrusted-data posture, AI disabled | n/a | n/a |
| **1B.2** Data contracts | Pydantic schemas for CISA KEV and a standard intelligence record; CVE format, date, and length validation; AI-analysis and human-review status fields | 7 | n/a |
| **1B.3** Secure config | Safe YAML loader; HTTPS-only, exact-hostname allowlist; rejects embedded credentials, odd ports, fragments, malformed URLs (SSRF-oriented) | parameterized | n/a |
| **1B.4** CISA collector | HTTPX collector, TLS verification, redirects disabled, bounded retries with backoff, streaming size cap, content-type and JSON validation, catalog count checks | 12 | n/a |
| **1B.5** Normalization | Source-to-standard field mapping, UUID5 IDs, rule-based tagging, conservative severity defaults | 10 | 48 |
| **1B.6** Deduplication | Dictionary-based dedup, latest-timestamp selection, deterministic tie handling, source attribution preserved | 10 | 58 |
| **1B.7** Persistence | Timestamped JSON snapshots, atomic writes, SHA-256 checksums, path restrictions, schema revalidation on load | 13 | 71 |
| **1B.8** Orchestration | `main.py` entry point, UTC logging, pipeline stats, end-to-end integrity checks, controlled exit codes | 13 | 84 |

**Notable live validations**

- **Dedup (1B.6):** 1,805 live records were deliberately duplicated to 3,610. The deduplicator retained 1,805 unique records and removed all 1,805 injected duplicates, with 100% of the originals retained.
- **Full pipeline (1B.8):** 1,805 collected → 1,805 normalized → 1,805 unique → 1,805 reloaded. Integrity check passed in 2.09 s.

**Troubleshooting note (1B.5):** Normalization tests failed after the schemas were expanded (source version, publication timestamp, supporting notes). Replacing the schema module with a consolidated implementation fixed it, and all 48 tests passed. This reinforced that schema changes ripple downstream and that regression tests catch integration breaks early.

---

## 4. Phase 1C: Security Hardening

**Method:** pip-audit (dependencies), Bandit (static analysis), statement and branch coverage, targeted adversarial regression tests, repository and secret hygiene checks, and finally threat modeling.

### 1C.1: Baseline audit

- pip-audit v2.10.1: **0** known vulnerabilities (installed and declared)
- Bandit v1.9.4: **0** findings across 956 lines
- Tests: 84/84 · Statement 95% · Branch 84% · Combined 93%
- Secret and repository hygiene verified (`.env`, venv, coverage artifacts, snapshots, and audit reports are all git-ignored; only `.env.example` was found)

![Coverage baseline: 93% combined](images/coverage-1c1-baseline-93.png)

*Weakest areas at baseline: `config_loader.py` (85% combined), `json_storage.py` (89%), `main.py` (95%), `cisa_collector.py` (94%).*

### 1C.2: Configuration security regression tests

Added 30 adversarial tests covering malformed or missing config, **unsafe YAML object construction**, bad registries, wrong URL and allowlist types, explicit source enablement, case-insensitive hostnames, and standard HTTPS port handling.

![Coverage after configuration hardening: 96% combined](images/coverage-1c2-config-96.png)

### 1C.3: Storage hardening

- 50 MiB snapshot cap, 128-byte checksum-file cap, bounded reads
- SHA-256 format and encoding validation
- Strict JSON parsing: **duplicate key rejection**, **nonstandard constant rejection** (`NaN`/`Infinity`), top-level structure validation
- Improved atomic write handling, cleanup of incomplete snapshots, filename collision protection
- Live run re-verified: 1,805 records, integrity True, 2.27 s

![Coverage after storage hardening: 97% combined](images/coverage-1c3-storage-97.png)

### 1C.4: Collector hardening

- Revalidation of limits and source URL *before* every request
- Strict `Content-Length` validation; compressed-response rejection; declared-vs-received size consistency; empty-response rejection
- Duplicate JSON keys, nonstandard constants, and **duplicate CVE IDs** rejected
- Retry delay capped at 60 s
- Live run re-verified: 200 OK, 1 attempt, 1,805 records, 2.51 s

![Coverage after collector hardening: 98% combined](images/coverage-1c4-collector-98.png)

### 1C.5: Application integrity testing

Goal: **detected tampering, inconsistency, or incomplete processing must never yield a successful run.**

- Normalized-record verification: deterministic IDs, provenance, collection timestamps, source field comparisons, duplicate CVE detection
- Independent deep-copy baseline for dedup identity, content, and latest-record checks
- Tested same-count modifications, in-place mutations, storage failure propagation, sanitized exception logging, and entry-point behavior
- Third-party HTTP logging restricted
- Live run re-verified: 1,805 records, integrity True, 2.45 s, exit 0

![Coverage after application integrity testing: 99% combined](images/coverage-1c5-integrity-99.png)

### Hardening progression

| Metric | Baseline (1C.1) | 1C.2 | 1C.3 | 1C.4 | 1C.5 |
|---|---:|---:|---:|---:|---:|
| Automated tests | 84 | 114 | 139 | 184 | **231** |
| Statement coverage | 95% | 96% | 98% | 99% | **99%** |
| Branch coverage | 84% | 91% | 94% | 96% | **99%** |
| Combined coverage | 93% | 96% | 97% | 98% | **99%** |
| Executable statements | 453 | 453 | 499 | 533 | 574 |
| Uncovered statements | 24 | 16 | 11 | 7 | **4** |
| Partial branches | 13 | 7 | 6 | 4 | **1** |

*Remaining gap: 4 statements and 1 partial branch in `json_storage.py`. Engineering decision: stop chasing coverage for its own sake and prioritize threat modeling, dependency reproducibility, CI, and release prep.*

---

## 5. Phase 1C.6: Threat Model and Residual Risk Documentation

**Deliverables:** architecture (current and future agentic), data flow diagram, trust boundaries, asset inventory, STRIDE assessment, residual risk register, control traceability matrix, future AI threat assessment, and risk-acceptance requirements.

| Metric | Result |
|---|---:|
| STRIDE categories assessed | 6 |
| Protected assets | 14 |
| Trust boundaries (current / future) | 4 / 3 |
| Current threat scenarios | 17 |
| Documented security controls | 15 |
| Future AI threat scenarios | 14 |
| Residual risks: Critical / High / Medium / Low | 0 / 1 / 15 / 1 |

**Decisions:** STRIDE as the methodology; qualitative likelihood-impact scoring; implemented controls kept distinct from future requirements; deterministic processing preserved before AI; all external intelligence untrusted; **verified-run acceptance required before any automated downstream consumption**.

---

## 6. Phase 1D.1: Dependency Pinning and Reproducible Environments

**Goal:** Make the environment reproducible, harden the software supply chain, and confirm the 231-test and security baseline still holds.

**What was done**

- Documented Python 3.12.10 as the tested runtime and captured the original dependency inventory
- Split **runtime** (6 direct, 16 resolved packages) from **development** (5 additional direct, 49 resolved) dependencies
- Generated lock files with **SHA-256 artifact hashes**: 243 runtime, 752 development, 2 bootstrap (997 total)
- Verified **binary-only, hash-enforced installs** in independent runtime and development environments (0 dependency conflicts)
- Reproduced the full regression baseline and left the original working environment untouched (0 changes detected)

| Regression check | Result |
|---|---:|
| Tests passed | 231 (65 functional, 166 security-focused) |
| Combined coverage | 99.30% (proposed 98% minimum) |
| Bandit findings (1,260 lines) | 0 |
| Regression time | 20.25 s |

### Finding TL-SCA-001: Vulnerable bootstrap installer

| | |
|---|---|
| **Affected component** | pip 25.0.1 |
| **How it was found** | pip-audit on the *installed* environment (the lock files audited clean) |
| **Initial result** | 12 findings, 6 unique advisories, 1 package, exit code 1 |
| **Root cause** | Virtual environment creation bundled an outdated pip, outside the application dependency lock |
| **Remediation** | Added a dedicated bootstrap lock (`requirements-bootstrap.txt` → `requirements-bootstrap-lock.txt`), pinned pip 26.3 with hash verification, and updated the provisioning sequence |
| **Verification** | Re-audit plus a fresh runtime environment: 0 vulnerabilities, exit code 0 |
| **Status** | Remediated and verified in tested environments |

**Final audits:** all 7 targets (bootstrap, runtime, and development locks; remediated runtime, development, and newly provisioned environments; resolution tooling) reported 0 known vulnerabilities.

**Live pipeline across clean environments**

| Metric | Runtime | Development | Remediated runtime |
|---|---:|---:|---:|
| Records collected / normalized / unique / reloaded | 1,805 | 1,805 | 1,805 |
| Duplicates removed | 0 | 0 | 0 |
| Integrity verified | True | True | True |
| Execution time | 2.20 s | 2.26 s | 2.27 s |
| Exit code | 0 | 0 | 0 |

**Decisions:** keep previously verified dependency versions; separate packaging infrastructure from application dependencies; require hash verification and binary-only installs; isolate resolution tooling; audit both declarations *and* installed environments.

**Limitations:** hashes don't prove publisher authenticity; audits can't catch malicious or undisclosed vulnerabilities; cross-platform reproducibility is unverified (Windows baseline only); the Python interpreter itself isn't assessed; bootstrap remediation still runs the bundled installer once; resolution tooling has no hash-locked file yet; CI enforcement is pending.

**Cost:** $0.00 in additional API or infrastructure spend.

---

## 7. Key Residual Risks

- **No DNS-level SSRF protection or network egress restriction** (URL validation alone doesn't eliminate SSRF)
- **Checksums prove integrity, not authenticity** (SHA-256 doesn't authenticate the source)
- **Persistence is not fully transactional**, so failed runs may leave unverified snapshots; filesystem race conditions are possible; no retention policy
- **Size limits don't bound parsing memory or time**; no strict end-to-end timeout; no `Retry-After` handling
- **Verification shares the app's trust boundary** and adds memory overhead via deep copies
- **Structurally valid ≠ trustworthy:** intelligence can still be misleading or adversarial (including prompt injection once AI is introduced)
- **Tie handling:** identical collection timestamps retain the first record encountered
- **Compressed-response rejection** may limit future provider compatibility
- **Supply chain:** package hashes don't prove publisher authenticity, the bootstrap installer is still executed once, resolution tooling isn't hash-locked, the Python interpreter is unassessed, and cross-platform reproducibility is unverified
- **High coverage and clean scans do not prove the absence of vulnerabilities**
- **AI-specific controls are out of scope** for the foundational MVP

---

## 8. Lessons Learned (writeup-ready)

1. **Build the deterministic foundation first.** AI analysis is far easier to secure when the data underneath it is validated, provenance-tracked, and integrity-checked.
2. **Validation is not verification.** Schema checks improve integrity but don't establish factual accuracy or stop prompt injection.
3. **Fail closed, and verify before succeeding.** The pipeline can only report SUCCESS after end-to-end consistency checks pass.
4. **Adversarial tests find what happy-path tests miss:** duplicate JSON keys, `NaN` constants, compressed responses, oversized or mismatched bodies, same-count tampering.
5. **Coverage is a signal, not proof.** The numbers helped guide the work, but threat modeling is what exposed the residual risks.
6. **Schema changes need regression tests.** The 1B.5 failure showed how data-contract changes break downstream components.
7. **Document limitations honestly.** Every phase lists residual risks, which makes the project more credible, not less.
8. **Audit what's installed, not just what's declared.** Clean lock files hid a vulnerable pip that virtual environment creation had bundled in (TL-SCA-001). Scanning the real environment caught it.
9. **Reproducibility is a security control.** Hash-pinned, binary-only installs mean a rebuilt environment matches the tested one, and the 231-test baseline reproduced with no changes.

---

## 9. Next Steps

- [ ] Review and commit the Phase 1C.6 threat model documentation (if not already pushed)
- [x] **Phase 1D.1:** Dependency pinning and reproducible environments
- [ ] **Phase 1D.2:** GitHub Actions CI with automated security gates (tests, Bandit, pip-audit, 98% coverage threshold)
- [ ] Hash-locked lock file for dependency resolution tooling
- [ ] Verify cross-platform reproducibility (beyond Windows)
- [ ] Foundational MVP release preparation
- [ ] Use the residual-risk roadmap as the entry point for future agentic and AI security controls

TL-CI-001
Open

Incomplete Dependency Audit Evidence

Proposed severityMedium
CategorySoftware composition analysis / CI security assurance
DescriptionThe bootstrap dependency audit returns a successful exit code despite reporting zero assessed dependencies.
Potential impactIncomplete security assessments may be incorrectly accepted as successful.
Compensating controlsIndependent installed runtime and development environment audits, explicit installer version verification, and hash-verified dependency installation.
Root causeUnder investigation.
Proposed remediationCorrect audit configuration and implement independent security evidence completeness validation.

Phase 1D.2D — Dedicated CI Security Validation

Introduced a dedicated CI security validation module to separate security policy enforcement from workflow orchestration. This architectural decision supports separation of concerns, maintainability, defense in depth, least-privilege workflow execution, and DevSecOps practices.

Independent evidence validation was introduced following the discovery of an incomplete dependency audit that returned a successful exit code despite assessing zero packages.

Initial security assessments identified potentially unsafe XML parsing and unsupported development dependency lock syntax. Both issues are undergoing remediation before integration into the hosted CI pipeline.

Status: Security hardening in progress.


### Phase 1D.2D.5 — CI Security Integration Testing

Date: 2026-11-28
Status: Local verification complete

#### Implementation
- Expanded CI security regression tests from 86 to 120.
- Implemented end-to-end synthetic evidence validation.
- Enforced independent application regression baseline of 231 tests.
- Enforced minimum 98% combined CI module coverage.
- Expanded mandatory CI evidence inventory to nine reports.
- Verified CLI success and failure handling.
- Added workflow-level CI module coverage enforcement.

#### Verification Results
- CI security module tests: 120 passed.
- CI security module combined coverage: 98.67%.
- Previous hosted CI module coverage: 87.11%.
- Coverage improvement: 11.56 percentage points.
- Full regression suite: Passed.
- Bandit security assessment: Passed.
- Git whitespace validation: Passed.

#### Residual Limitations
- Two uncovered statements and one partial branch remain.
- Application regression baseline verifies test quantity,
  not individual test identities.
- Evidence validation does not provide cryptographic
  authentication of report provenance.

#### Next Steps
- Hosted positive CI verification.
- Controlled hosted failure testing.
- Security findings closure and documentation.


### Phase 1D.2D.6–8 — Hosted CI Verification and Security Closure

Date: 2026-11-28
Status: Security verification complete; documentation closure pending

#### Hosted Positive Verification

- Application regression tests: 231 passed.
- CI security module tests: 120 passed.
- Total regression tests: 351 passed.
- Failed tests: 0.
- Skipped tests: 0.
- Application combined coverage: 99.30%.
- CI security module combined coverage: 98.67%.
- Mandatory evidence reports: 9 of 9.
- Known dependency vulnerabilities: 0 reported.
- Bandit findings: 0.
- Bandit lines analyzed: 1,672.

#### Controlled Hosted Failure Testing

Objective:
Verify that the CI pipeline fails closed when presented
with incomplete dependency security evidence.

Method:
- Created an isolated CI negative testing branch.
- Executed the standard security and regression assessments.
- Replaced the bootstrap audit report with an empty
  dependency inventory before independent validation.
- Preserved the resulting security evidence artifacts.

Expected Result:
The independent evidence validator rejects the incomplete
assessment and returns a nonzero exit code.

Actual Result:
CI evidence validation failed: Empty or invalid dependency
assessment: bootstrap-audit.json

Expected exit code: 1
Actual exit code: 1

Assessment: PASS

#### Security Findings Disposition

- TL-SCA-001: Remediated and verified.
- TL-CI-001: Remediated and verified.
- TL-CI-002: Remediated and verified.
- TL-CI-003: Remediated and verified.
- TL-CI-004: Remediated and verified.

#### Residual Limitations

- Hosted verification currently targets Windows.
- Security evidence is not cryptographically authenticated.
- Dependency assessments identify known vulnerabilities
  available to the configured vulnerability data source.
- Application regression baseline verifies test quantity,
  not individual test identities.
- Two CI module statements and one partial branch remain
  uncovered.
- Controlled hosted failure testing demonstrates rejection
  of incomplete bootstrap evidence, not every possible
  CI/CD compromise.
- Software supply-chain risks remain subject to ongoing
  assessment and dependency governance.

#### Conclusion

ThreatLens demonstrated independent security evidence
validation, reproducible dependency installation,
automated security and regression assessments, coverage
threshold enforcement, and fail-closed behavior under
controlled incomplete evidence conditions.

## December 8, 2026 — Local intelligence dashboard

Added a Next.js workbench in `dashboard/` and a read-only FastAPI service in `src/api.py`. Overview presents catalog totals and recently added records. Intelligence supports search, pagination and record details. Research, Reports, Human Review and Publishing are labeled **Not implemented**. Keeping the API beside the Python pipeline and the UI under one directory avoids moving collector modules, storage paths, or CI evidence.

`npm run dev` starts both services on loopback. The dashboard uses the existing processed snapshots and reuses bounded storage reads, checksum verification and schema validation. The CLI remains the collection entry point. Invalid snapshots produce a sanitized error. Both services validate the Host header, and the frontend renders advisory text without opening links embedded in the source.

Local verification results

- 366 tests passed with 99.34% combined application coverage. This includes 15 new tests for the API and its connection to the pipeline.
- The independent CI evidence suite passed all 120 tests with 98.67% combined coverage. Both existing 98% gates passed.
- Python compilation and dependency consistency checks passed. Bandit scanned 1,739 lines with zero findings or skips. The scan used a workspace-local cache because the sandbox blocked the default cache.
- The bootstrap, runtime and development Python lock audits, local development environment audit, and npm audit reported no known vulnerabilities.
- The Next.js production build passed. An HTTP smoke test reached all six dashboard sections, found a catalog record through search, verified the health endpoint and confirmed rejection of non-loopback Host headers. Both listeners bound to `127.0.0.1`, and the dashboard displayed the existing 1,805-record snapshot.

The smoke test reused an existing snapshot. Live collection, hosted CI and an audit of a separately installed runtime environment were outside this local verification. Agent execution and the review and publication workflows remain future work.

### Project layout update

Moved the Next.js app to `frontend/`, normalization and deduplication to `src/normalizers/`, and snapshot persistence to `src/storage.py`. Moved the collection pipeline and integrity checks into `src/workflow.py`, with `main.py` retaining the CLI entry point and exit codes. Added reserved locations for agents and LLM integration.

Moved the local report directory under `data/` and the Python requirements, constraints and hash locks into `docs/`. Updated the npm scripts, imports, hosted CI paths and independent CI evidence validator to use the new locations. Local verification passed all 366 tests with 99.35% application coverage and all 120 CI evidence tests with 98.67% coverage. Bandit reported zero findings. The Next.js build and loopback startup check passed, and the dashboard rendered the existing 1,805-record snapshot.

### Multi-source collection and enrichment

Enabled recent NVD publications, FIRST EPSS enrichment, CISA cybersecurity advisories, and Cisco Talos RSS in the source registry. Reused the bounded, allowlisted HTTPX transport across collectors and promoted the existing defusedxml pin into the runtime lock. The optional NVD key is restricted to the NVD host. The collection workflow isolates expected source failures and preserves unknown CVSS, EPSS and KEV values. The read-only dashboard adds source filters, CVE and text search, score details, and source links.

Local verification passed 393 tests, with 99.15% combined application coverage and 98.67% CI evidence module coverage. Bandit scanned 1,996 lines with zero findings or skips. Five dependency audits reported zero known vulnerabilities. The independent validator accepted all nine locally generated reports. The frontend production build passed.

A live run without credentials saved a verified partial snapshot with 2,072 records, including 1,815 CISA KEV entries, 250 NVD publications and 7 Cisco Talos items. FIRST EPSS scores were present. CISA's advisory endpoint returned HTTP 403 to the HTTPX collector in this environment. Mocked tests verified advisory parsing and continued collection during source failures. A separate loopback session started with `npm.cmd run dev` and verified source filtering, scored CVE search, source links, and unavailable fields against that snapshot.

### Operator-initiated research

Added the shared, hash-locked OpenAI Responses client, research schemas and agent, loopback research endpoint, and dashboard form. Research checks selected records against the latest verified snapshot, correlates authorized records and EPSS by CVE, and separates source-reported facts from AI assessments. The API rejects invalid citations and unsupported CVE references before saving the result and checksum under `data/research/`. The model has no tools. The provider receives bounded topic and evidence data after a deliberate submission. Provider errors are sanitized.

Local verification passed 423 tests with 98.60% combined application coverage and 98.67% CI evidence module coverage. Bandit reported zero findings across 2,373 lines. All five dependency audits reported no known vulnerabilities, and the independent validator accepted all nine reports. The frontend build passed. A headless browser connected to an isolated `npm.cmd run dev` session and verified search, selection, topic submission, saving, and citation navigation with a mocked OpenAI response. Live provider access and analytical accuracy were outside this verification.

### Explicit research and writing workflow

Added the writing workspace with research reuse, multi-CVE input, three article formats, optional instructions, and AI revision feedback. It uses the shared tool-free client and validated research citations. A persisted AI switch, duplicate receipts, daily request and call-slot limits, and reported token totals govern the explicit AI actions. Navigation, refresh, preview, and manual save have no model call path.

Generated and edited Markdown is stored as a new local draft revision with checksum-verified metadata. The finished and published directories are reserved for Phase 6. Generated data is ignored by Git.

Local verification passed 438 tests with 98.66% combined application coverage and 98.67% CI-validator coverage. Bandit reported zero findings, five dependency audits reported no known vulnerabilities, and the independent validator accepted all nine local reports. The frontend built successfully. An isolated `npm.cmd run dev` browser run with a mocked provider confirmed that navigation and refresh left usage unchanged, and verified combined writing, citation preview, manual saving without AI, Markdown download, AI revision, and the persisted disable switch.

### Human review and local publication

Added Human Review and Publishing views for drafts, finished articles, and recorded publications. Explicit approvals bind to the selected revision and its exact Markdown SHA-256. Revisions preserve history and clear active approval. The server verifies finished bytes before moving them into published storage and records optional publication details after confirmation. Rejection, editing, approval, export, and recording publication are local operations. Only requesting an AI revision from the review workflow can call the model.

Local verification passed 447 tests with 98.84% combined application coverage and 98.67% CI-validator coverage. Bandit reported zero findings, and the evidence validator accepted all nine reports using the existing audits for unchanged dependencies. A browser run through an isolated `npm.cmd run dev` session verified approval, invalidation after editing, reapproval, copy, download, and local publication with zero AI requests.

### Historical snapshot recovery and dashboard restart

Verified nine raw CISA KEV catalogs and nine processed snapshots in `data/raw/` and `data/processed/`. All 18 SHA-256 sidecars matched, and all payloads passed the existing storage and schema checks. Eight historical collections contain 1,805 KEV records each. The latest processed snapshot, collected December 8, 2026 at 7:25 p.m. Central time, contains 2,072 records. Earlier dashboard smoke-test copies of that snapshot and its sidecar matched the persistent files byte-for-byte. The search found no missing or unrecoverable snapshot pairs. Recovery used the files in place.

The folder restructure retained project-root-relative storage. The dashboard now asks the shared storage layer for the newest verified processed snapshot and falls back through older files if a checksum, schema, or path check fails. If every candidate fails, the API reports that no saved snapshot could be verified. Lookup preserves historical files and makes no collection or AI requests.

Added a regression test that runs a mocked CLI collection and opens fresh dashboard API instances from different working directories. Integrity tests cover tampering, missing sidecars, invalid schemas, and preservation of fallback files. Two isolated `npm.cmd run dev` launches read the same existing 2,072-record snapshot over loopback. All 451 tests passed with 98.85% application coverage. The 120 CI evidence tests passed with 98.67% coverage. Bandit reported zero findings, all five Python audits and the npm audit reported zero known vulnerabilities, and the CI evidence validator accepted all nine reports.

### Persistent intelligence and research library

Added an on-demand index over checksum-verified local files. New collection snapshots include UTC timestamps, source status, raw catalog references, normalized records, and collection status. Historical list-format snapshots remain readable. Saved AI assessments retain the original collection ID and reported input and output token counts. Articles retain their research IDs, and the library follows those links to display each article's review or publication status.

The dashboard offers collection and research search, integrity status, counts, previews, and original JSON downloads. Backup export preserves snapshot IDs, payload bytes, and checksums. Restore checks the manifest, paths, data schemas, source links against the source registry, and local conflicts before creating files. Re-importing an identical backup leaves existing files in place. Tests cover passive operations, explicit writing, corrupted entries, unsafe links and paths, and repeated restoration.

Local verification passed all 468 tests with 98.75% combined application coverage and 98.67% CI evidence module coverage. Bandit reported zero findings across 3,294 lines. Five Python dependency audits and the npm audit reported zero known vulnerabilities. The CI evidence validator accepted all nine reports, and the Next.js production build passed. An isolated `npm.cmd run dev` session verified library search, previews and downloads for raw catalogs, processed snapshots and research, single-entry backup export, and a full 19-entry backup round-trip with zero duplicate writes. Verification used no live AI calls.

### Explicit refresh and snapshot comparison

Added dashboard refresh through the CLI collection pipeline. NVD requests recent modifications with bounded, rate-limited pagination. Approved RSS and Atom feeds use publication and update timestamps. The pipeline merges observations with the latest verified collection by source-scoped identity, gives newer upstream revisions precedence, retains records across feed rollover and source failures, and records the baseline, counts, and source statuses in each new snapshot.

Library controls open verified snapshots, compare two snapshots by record and changed fields, and run explicit AI analysis using the selected historical snapshot. Browsing and comparison read local files. Refresh uses collectors only, and analysis uses the existing provider limits, evidence validation, and research storage.

Local verification passed 480 tests with 98.67% application and CI evidence module coverage. Bandit reported zero findings across 3,433 lines. Five Python dependency audits and the npm audit reported zero known vulnerabilities, and the evidence validator accepted all nine reports. The Next.js production build passed. A headless browser used an isolated `npm.cmd run dev` session to verify navigation and reload, both refresh buttons, comparison, and explicit analysis of the older snapshot. The smoke test recorded two mocked collections and one mocked AI call, all after explicit clicks.

### Citation transparency

Research now preserves the original citation URL, collection endpoint, and source publication and retrieval timestamps when available. The Research and Library pages link assessment markers to source-reported excerpts. Human Review shows the same evidence and dates alongside AI uncertainties and highlights uncited paragraphs and CVEs missing from the cited evidence. The checks identify gaps for a reviewer while source interpretation remains a human decision.

The writing and manual editing paths build a References section from saved, authorized research. Manual revisions retain earlier references without assigning an inline marker to newly written claims. AI revisions preserve existing inline markers. Invalid citation destinations and fabricated markers are rejected. Approval and publication require at least one verified inline citation and its References section. The existing SHA-256 approval binds both to the article text. Historical files remain intact. A legacy draft missing its References section can be saved as a new revision before approval or publication.

Local verification passed 494 tests with 98.34% application coverage and 98.67% CI validator coverage. Bandit reported zero findings, and the CI validator accepted the security reports using the existing audits for unchanged dependency locks. The Next.js production build passed. An isolated `npm.cmd run dev` session verified clickable research and article citations, source dates and warnings in Human Review, rejection of an uncited draft, and exact Markdown after approval and local publication. Verification made no live AI calls.

## Phase 8 workbench and documentation

### Dashboard refinement

Organized the sidebar into Intelligence, Snapshots & Research Library, Research, Reports, Human Review, Publishing, and Settings. The logo retains access to Overview. Added descriptions, responsive navigation and clearer catalog loading, empty, error and status states. Moved the existing AI switch and usage display to Settings.

The catalog filters and sorts the verified snapshot before returning a page. Topics come from the source record's stored intelligence type. Publication dates are inclusive UTC ranges, EPSS accepts percentage bounds, and unavailable metadata stays distinct. A handoff supports up to eight records on the current page. Research and Reports validate the incoming IDs and snapshot before showing the selection. Starting research or drafting remains an explicit action.

### Documentation update

Updated installation and operation, architecture, trust boundaries, dependency governance, and the lab case study through Phase 8. The [README](../README.md) separates the original proposal and hosted baseline from the completed workbench and future roadmap.

### Local verification

| Check | Result |
|---|---|
| Python functional and security regression suite | 500 passed, including 380 application tests and 120 CI evidence tests |
| Application statement and branch coverage | 98.36%, passing the 98% gate |
| Separate CI evidence module run | 120 passed, 98.67% coverage, passing the 98% gate. These tests also appear in the full suite. |
| Python compile and dependency consistency | Passed. Both the hash-locked runtime and local development environments passed `pip check`. |
| Bandit | Zero findings across 3,631 lines. Used a workspace-local plugin cache on Windows. |
| Python dependency audits | Zero known vulnerabilities reported. Bootstrap, runtime, and development locks covered 1, 29, and 62 packages. The installed runtime and development audits covered 30 and 62 packages. |
| Frontend dependency audit | `npm.cmd audit --json` reported zero known vulnerabilities. |
| Frontend build | `npm.cmd run build` passed. |
| Loopback smoke checks | All seven pages and Overview returned HTTP 200 via an isolated `npm.cmd run dev` session. Checks covered pagination, empty results, an invalid EPSS range, both record handoffs, and a stale selection. AI usage was unchanged. |
| CI evidence validation | The independent validator accepted all nine freshly generated reports in the separate local `ci-artifacts/phase8/` directory. Prior evidence was retained. |

The first installed-runtime audit used an older environment whose inventory missed current locked packages. Rebuilt the runtime from the bootstrap and runtime hash locks, then reran the audit and independently checked the package inventory. The reported result is from that rebuilt environment.

Verification used saved snapshots and automated fixtures or mocks. The Phase 8 run included no live AI requests, live collection, hosted CI run, or interactive browser and viewport evaluation. The earlier hosted and browser results remain recorded above.
