# ThreatLens | Engineering a secure AI-assisted intelligence workbench

**Technical lab case study** · Cyber Grad Chronicles · Agentic AI Security Lab

## Problem and approach

Threat intelligence research requires filtering changing feeds, preserving provenance, and separating source claims from analyst judgment. This project began with a deterministic CISA KEV pipeline, then added a local workbench for multi-source collection, AI-assisted research and writing, and human approval of Markdown. The engineering question was which controls could be verified independently of a model's behavior.

The project combines implementation, STRIDE analysis, adversarial regression tests, mocked provider workflows, static analysis, dependency audits, and CI evidence validation. The [portfolio overview](portfolio.md) shows the final architecture and a synthetic, credential-free demo. The [development log](development-log.md) preserves the implementation sequence and verification evidence.

## Engineering decisions

| Challenge | Decision and trade-off |
|---|---|
| Source formats, repeated observations, and outages | Use bounded, exact-host HTTPS collectors for CISA KEV, NVD, FIRST EPSS, and approved feeds. Validate responses, normalize provenance, and deduplicate by source and stable UUID. Recent updates merge into the last verified snapshot, retaining earlier observations through feed rollover or failure. Source statuses and scoring dates help explain partial coverage and stale observations. |
| Local history and recovery | Store versioned JSON and SHA-256 sidecars, revalidate on read, and fall back to the newest verifiable snapshot. Keep research linked to the exact collection and drafts linked to the research. Stage and check backups before adding entries. File digests detect corruption and mismatches. Authenticated provenance would require a separate trust mechanism. |
| Prompt injection and fabricated citations | Keep instructions separate from source excerpts, bound the data and output, and call the Responses API with structured output and zero tools. Validate citation identifiers locally and generate links from stored evidence. Use explicit actions, a persisted AI switch, duplicate detection, and daily reservations to bound usage. A valid citation still needs a reviewer to check claim support. |
| Approval and export | Separate research, writing, and approval. Review displays the source excerpts, citation warnings, revision, and digest. Approval binds to exact Markdown bytes. Edits clear prior approval, and approved export rechecks the revision and evidence. Draft exports remain available for editing. The operator publishes externally and can record that action locally. |

## Security findings and lessons

- **An empty audit can look successful.** During foundation CI work, the bootstrap audit exited successfully with an empty inventory. The pipeline switched to explicit locked dependency collection. An independent validator now checks package inventories, scan results, regression evidence and both coverage gates. A controlled hosted test replaced the bootstrap report with an empty inventory and verified rejection with exit code 1. A successful scanner process alone provided insufficient evidence.
- **Preview safety and export safety differ.** The local preview showed manual HTML as text, but another Markdown renderer could interpret exported content. The audit extended the article body checks to manual revisions and made approved export recheck references and stored bytes. Managed citation links remained available.
- **A precheck does not prevent a concurrent overwrite.** A destination could appear between the initial snapshot check and file publication. Exclusive publication now preserves the competing file. A regression test forces the collision and checks that the existing bytes survive.
- **Loopback and logging still matter.** The API rejects a supplied foreign Origin on mutation requests, alongside Host checks, explicit action headers, and absent CORS permissions. Next.js development traces were disabled after the browser check revealed request URLs and server-action arguments in logs. A rerun confirmed synthetic query, topic and feedback markers were absent.

## Verified results

| Evidence | Recorded result |
|---|---|
| Historical live CISA KEV baseline, November 25, 2026 | 1,805 records collected and reloaded in 2.45 seconds. |
| Historical hosted CI baseline, November 28, 2026 | 351 tests, including 231 application tests. Application coverage was 99.30% and CI evidence coverage was 98.67%. Bandit reported zero findings across 1,672 lines and dependency audits reported zero known vulnerabilities. The validator accepted all nine reports and rejected the controlled empty inventory. |
| Final local MVP gates | 506 tests passed. Application coverage was 98.26% and CI evidence module coverage was 100.00%, exceeding both 98% thresholds. Bandit reported zero findings across 3,625 lines. The Python and npm audits reported zero known vulnerabilities, the production build passed, and all nine CI reports were accepted. |
| Phase 9 mocked browser audit | Collection, research, writing, AI revision, human approval, Markdown download, and local publication recording passed. The downloaded SHA-256 matched approval. Only the three explicit model actions changed the mock usage ledger. |
| Portfolio fixture browser run | The documented fixture reached approved export. The downloaded digest matched approval, and the usage ledger recorded only the three deliberately triggered mock operations. The sample brief is available with the walkthrough. |
| Final clean-install check | The lockfile install and loopback launch passed without credentials. A separate live public-source collection yielded 3,639 verified records with partial coverage while CISA advisories were unavailable. AI usage stayed at zero. |

These results apply to the recorded runs. The [final readiness review](development-log.md#final-release-readiness-review) confirms the local gate results. The [Phase 9 audit](development-log.md#phase-8-implementation-audit) records the mocked approval and export checks. The [approved sample brief](portfolio-sample.md) uses synthetic evidence.

### Historical coverage evidence

The original Phase 1 baseline was 93% combined coverage. The reports below show the subsequent hardening stages. The final MVP gates appear in the table above.

![Historical coverage report showing 96% combined coverage](../images/coverage-1c2-config-96.png)

*Configuration hardening brought combined coverage to 96%.*

![Historical coverage report showing 97% combined coverage](../images/coverage-1c3-storage-97.png)

*Storage hardening brought combined coverage to 97%.*

![Historical coverage report showing 98% combined coverage](../images/coverage-1c4-collector-98.png)

*Collector hardening brought combined coverage to 98%.*

![Historical coverage report showing 99% combined coverage](../images/coverage-1c5-integrity-99.png)

*Application integrity tests brought combined coverage to 99%.*

## Remaining limitations and next steps

- **Model behavior.** Mocked checks verify authorization, data boundaries and validation. Live-model accuracy, prompt-injection resistance, and reviewer agreement remain unmeasured. A next study could compare claim support against a labeled set of public sources.
- **Deployment boundary.** The workbench assumes a trusted local workstation. A multi-user deployment would need authenticated operator and reviewer identities, stronger egress controls, and a separate review of data retention and secrets.
- **Durability and provenance.** Checksums and exclusive writes provide file-level integrity, while snapshot pairs and SQLite transitions span separate operations. Signed provenance and crash-atomic persistence remain future work.
- **Coverage and costs.** Collection windows may miss updates after an outage. Cross-source corroboration and reliable backfill remain open. Usage reservations track local operations and provider-reported tokens. SDK retries and billing can differ.

## References

- [Portfolio overview and synthetic demo](portfolio.md)
- [System architecture](architecture.md)
- [Threat model](threat-model.md)
- [Dependency governance](dependency-management.md)
- [Development and verification history](development-log.md)
