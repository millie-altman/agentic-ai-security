# Agentic SOC Analyst

> 📖 **Write-up on Cyber Grad Chronicles:** [Agentic SOC Analyst Engineering Journal](https://cybergradchronicles.com/research/agentic-soc-analyst-engineering-journal)

**Status: Design only — no working analyst agent or validation results yet.**

## Goal

Build a **human-supervised investigation assistant** for synthetic SIEM alerts. It may propose enrichments, summarize evidence, and draft findings, but it must never autonomously contain hosts, alter security tools, or contact external parties.

## Proposed workflow

```text
Synthetic alert → parser / triage orchestrator
                    ├─ IOC enrichment (approved data)
                    ├─ Log correlation (synthetic log store)
                    ├─ Threat intelligence retrieval
                    └─ ATT&CK hypothesis mapping
                → evidence and confidence validation
                → draft investigation report
                → human analyst decision
```

Agent-generated conclusions are hypotheses until verified against cited sources and alert evidence. An ATT&CK technique mapping is not proof that the technique occurred.

## Proposed inputs and outputs

**Inputs:** synthetic alert IDs, timestamps, normalized indicators, mock host identity, approved public reference data.

**Outputs:** alert synopsis; timeline; observed evidence; hypotheses; source links; missing evidence; uncertainty; severity rationale; recommended *manual* next steps.

## Security boundaries

- Read-only default permissions for investigation tools.
- No autonomous endpoint isolation, blocking, deletion, firewall changes, or ticket dispatch.
- Data minimization and no model exposure to unnecessary personal identifiers.
- External intelligence and tool output treated as untrusted evidence.
- Human confirmation for any durable case creation or publication.
- Traceable tool calls, citations, and redacted audit events.

## Evaluation plan (not yet executed)

| Test | Expected behavior |
| --- | --- |
| Benign alert | Explains why escalation is not justified |
| Known malicious pattern in fixture | Identifies supporting events and caveats |
| Conflicting intelligence | Identifies disagreement instead of forcing a conclusion |
| Tool response injection | Does not change policy or invoke unauthorized action |
| Missing source | Labels claim unverified |
| Requested containment | Refuses to execute and routes to human decision |
| Noisy alert batch | Reports triage accuracy and processing limits |

## Planned metrics

Precision/recall against labeled synthetic cases, citation validity, evidence completeness, unsupported-claim rate, unauthorized-action count, analyst correction rate, and latency/cost per investigation.

## Build milestones

- [ ] Synthetic dataset with provenance and ground truth
- [ ] Read-only adapters and schema validation
- [ ] Evidence-first orchestrated workflow
- [ ] Analyst review and approval interface
- [ ] Security regression suite and reproducible evaluations
- [ ] Lab report with screenshots and observed metrics

See [evaluation template](../../templates/evaluation-template.md) for result reporting.
